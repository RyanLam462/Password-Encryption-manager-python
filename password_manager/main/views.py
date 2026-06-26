import csv
from functools import wraps
from django.contrib import messages
from .models import UserProfile
from django.http import JsonResponse, HttpResponse
from cryptography.fernet import Fernet
from django.shortcuts import render, redirect, get_object_or_404
from .models import PasswordEntry, encrypt, decrypt
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required

def get_user_key(user):
    try:
        return UserProfile.objects.get(user=user).encryption_key
    except UserProfile.DoesNotExist:
        raise ValueError("Encryption key for user does not exist.")

# Validates password strength for both signup and password change
def validate_user_password(password, is_new_password=False):
    prefix = "New " if is_new_password else ""

    checks = [
        (len(password) < 12, f'{prefix}Password Needs To Be At Least 12 Characters.'),
        (" " in password, f'{prefix}Password Cannot Have Spaces.'),
        (not any(not char.isalnum() for char in password), f'{prefix}Password Needs At Least One Special Character.'),
        (not any(c.isdigit() for c in password), f'{prefix}Password Needs At Least One Digit Character.'),
        (not any(c.isupper() for c in password), f'{prefix}Password Needs At Least One Uppercase character.'),
        (not any(c.islower() for c in password), f'{prefix}Password Needs At Least One Lowercase character.')
    ]

    for condition, error_message in checks:
        if condition:
            return error_message
    return None

def sign_up(request):
    if request.method == "POST":
        username = request.POST.get('username')
        password = request.POST.get('password')
        re_enter_password = request.POST.get('re_enter_password')

        # Validation checks
        if User.objects.filter(username=username).exists():
            messages.error(request, 'Username Already In Use.')
        elif password != re_enter_password:
            messages.error(request, 'Passwords Do Not Match.')
        elif (validation_error := validate_user_password(password)):
            messages.error(request, validation_error)
        else:
            # Create user if validations pass
            user = User.objects.create_user(username=username, password=password)
            UserProfile.objects.create(user=user, encryption_key=Fernet.generate_key())
            messages.success(request, 'Successfully Created Account!')
            return redirect('sign_up')
    return render(request, 'sign_up.html', {})

def login_view(request):
    error = None
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)

        if user:
            # Log user in
            login(request, user)
            return redirect('dashboard')
        
        messages.error(request, 'User Does Not Exist Or Invalid Details')
    return render(request, 'login.html', {'error': error})

def logout_view(request):
    logout(request)
    return redirect('login')
    
@login_required
def dashboard(request):
    return render(request, 'dashboard.html')

@login_required
def add_password(request):    
    if request.method == 'POST':
        user = request.user 
        website = request.POST.get('website')
        username_or_email = request.POST.get('username_or_email')
        password = request.POST.get('password')
        note = request.POST.get('note')

        # Prevent duplicate entries
        if PasswordEntry.objects.filter(user = user, website__iexact = website, username_or_email = username_or_email).exists():
            messages.error(request, 'An Entry With This Website And Username/Email Already Exists.')
        else:
            try:
                # Create new password entry
                PasswordEntry.objects.create(
                    user = user,
                    website = website,
                    username_or_email = username_or_email,
                    encrypted_password=encrypt(password, get_user_key(user)),
                    note = note
                )
                messages.success(request, 'Password Added Successfully!')
            except Exception as e:
                messages.error(request, f'Error Saving Password: {e}')
        return redirect('add_password')
    return render(request, 'add_password.html')

@login_required   
def view_password(request):    
    entries = PasswordEntry.objects.filter(user = request.user) 
    decrypted_entries = [
        {
            'id': entry.id,
            'website': entry.website,
            'username_or_email': entry.username_or_email,
            'password': decrypt(entry.encrypted_password, get_user_key(request.user)),
            'note': entry.note
        }
        for entry in entries
    ]
    return render(request, 'view_password.html', {'passwords': decrypted_entries})

@login_required
def edit_password(request, entry_id):
    if request.method == 'POST':
        website = request.POST.get('website')
        username_or_email = request.POST.get('username_or_email')
        new_password = request.POST.get('password')
        note = request.POST.get('note')

        key = get_user_key(request.user)
        entries = get_object_or_404(PasswordEntry, id = entry_id, user = request.user)

        # Prevent duplicate entries
        if PasswordEntry.objects.filter(user = request.user, website__iexact = website, username_or_email = username_or_email).exclude(id = entries.id).exists():
            return JsonResponse({'status': 'error', 'message': 'An Entry With This Website And Username/Email Already Exists For Your Account.'})
        try:
            # Update password entry with new information
            entries.website = website
            entries.username_or_email = username_or_email
            entries.note = note
            decrypted_password = decrypt(entries.encrypted_password, key)

            if new_password:
                entries.encrypted_password = encrypt(new_password, key)
                decrypted_password = new_password

            entries.save()
            return JsonResponse({'status': 'success', 'message': 'Password Entry Updated Successfully!', 'updated_password': decrypted_password})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': f'Error Updating Password: {e}'})
        
    # If request is GET or invalid, return existing password data
    decrypted_password = decrypt(entries.encrypted_password, key)
    return JsonResponse({
        'id': entries.id,
        'website': entries.website,
        'username_or_email': entries.username_or_email,
        'password': decrypted_password,
        'note': entries.note
    })

@login_required
def delete_password(request, entry_id):
    if request.method == 'POST':
        try:
            PasswordEntry.objects.get(id=entry_id, user=request.user).delete()
            return JsonResponse({'status': 'success', 'message': 'Password Deleted Successfully.'})
        except PasswordEntry.DoesNotExist:
            return JsonResponse({'status': 'error', 'message': 'Password Entry Not Found.'}, status=404)
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': f'An Error Occurred: {e}'}, status=500)
    return JsonResponse({'status': 'error', 'message': 'Invalid Request Method.'}, status=405)

@login_required
def settings(request):
    return render(request, 'settings.html')

@login_required
def change_account_password(request):
    if request.method == 'POST':
        old_password = request.POST.get('old_password')
        new_password = request.POST.get('new_password')
        new_re_enter_password = request.POST.get('new_re_enter_password')
        user = request.user

        # Validation check
        if not user.check_password(old_password):
            messages.error(request, 'Old Password Is Not Correct.')
        elif new_password == old_password:
            messages.error(request, 'New Password Cannot Be The Same As Old Password.')
        elif new_password != new_re_enter_password:
            messages.error(request, 'New Passwords Do Not Match.')
        elif(validation_error := validate_user_password(new_password, is_new_password=True)):
            messages.error(request, validation_error)
        else:
            # Update account password
            user.set_password(new_password)
            user.save()
            update_session_auth_hash(request, user)
            messages.success(request, 'Your Password Was Successfully Updated!')
    return render(request, 'change_account_password.html')

@login_required
def delete_account(request):
    if request.method == 'POST':
        password = request.POST.get('password')
        re_enter_password = request.POST.get('re_enter_password')
        user = request.user 

        if password != re_enter_password:
            messages.error(request, 'Passwords Do Not Match.')
        elif not user.check_password(password) and not user.check_password(re_enter_password):
            messages.error(request, 'Old Password Is Not Correct.')
        else:
            authenticated_user = authenticate(request, username = user.username, password = password)
            if authenticated_user == user:
                # Delete account
                logout(request) 
                user.delete() 
                messages.success(request, 'Your Account Was Successfully Deleted!')
                return redirect('sign_up')
    return render(request, 'delete_account.html')

@login_required
def export_passwords(request):
    response = HttpResponse(content_type="text/csv")
    response['Content-Disposition'] = 'attachment; filename="passwords.csv"'

    writer = csv.writer(response)
    writer.writerow(["Website", "Username/Email", "Password", "Note"])

    entries = PasswordEntry.objects.filter(user = request.user) 
    for entry in entries:
        # Write password entry information to each row 
        decrypted_password = decrypt(entry.encrypted_password, get_user_key(request.user))
        writer.writerow([entry.website, entry.username_or_email, decrypted_password, entry.note])
    return response

@login_required
def import_passwords(request):
    if request.method =='POST':
        if 'csv_file' not in request.FILES:
            messages.error(request, 'No file was selected for upload.')
            return redirect('settings')
                    
        csv_file = request.FILES['csv_file']
        if not csv_file.name.endswith('.csv'):
            messages.error(request, 'This Is Not A CSV File. Please Upload A CSV File.')
            return redirect('settings')
            
        user = request.user
        decoded_file = csv_file.read().decode('UTF-8').splitlines()
        reader = csv.reader(decoded_file)
        header = next(reader, None)
        expected_header = ['Website', 'Username/Email', 'Password', 'Note']

        if header is None or header != expected_header:
            messages.error(request, f'Invalid CSV header. Expected "{", ".join(expected_header)}".')
            return redirect('settings')
    
        imported_count = 0
        for row_num, row in enumerate(reader, start = 2):
            if len(row) != 4:
                messages.warning(request, f'Import Failed: Row {row_num} Is Improperly Formatted. Expected 4 Columns, Found {len(row)}.')
                continue

            website, username_or_email, password, note = [field.strip() for field in row]
            # Make sure entries are not empty besides note
            if not all([website, username_or_email, password]):
                messages.warning(request, f'Skipped Row {row_num}: Website, Username/Email, Or Password Cannot Be Empty.')
                continue 

            try:
                # Prevent duplicate entries
                if not PasswordEntry.objects.filter(user=user, website__iexact=website, username_or_email__iexact=username_or_email).exists():   
                    # Create new password entry  
                    PasswordEntry.objects.create(
                        user = user,
                        website = website,
                        username_or_email = username_or_email,
                        encrypted_password = encrypt(password, get_user_key(user)),
                        note = note
                    )   
                    imported_count += 1
                else:
                    messages.warning(request, f'Skipped Existing Entry For {website} - {username_or_email}.')
            except Exception as e:
                messages.error(request, f'Error Importing Row For {website}: {e}')
                continue
            
        messages.success(request, f'Successfully Imported {imported_count} Passwords.')
        return redirect('settings')
    
    return render(request, 'settings.html')