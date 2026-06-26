from django.urls import path
from . import views

urlpatterns = [
    path('', views.sign_up, name='sign_up'),
    path('signup/', views.sign_up, name='sign_up'),
    path('login/', views.login_view, name='login'), 
    path('dashboard/', views.dashboard, name='dashboard'),
    path('logout/', views.logout_view, name='logout'),
    path('dashboard/add/', views.add_password, name='add_password'),
    path('dashboard/view/', views.view_password, name='view_password'),
    path('dashboard/view/edit_password/<int:entry_id>/', views.edit_password, name='edit_password'),
    path('dashboard/view/delete_password/<int:entry_id>/', views.delete_password, name='delete_password'),
    path('dashboard/settings/', views.settings, name='settings'),
    path('dashboard/settings/change_account_password', views.change_account_password, name='change_account_password'),
    path('dashboard/settings/export_passwords/', views.export_passwords, name='export_passwords'),
    path('dashboard/settings/delete_account', views.delete_account, name='delete_account'),
    path('dashboard/settings/import_passwords/', views.import_passwords, name='import_passwords'),
]
