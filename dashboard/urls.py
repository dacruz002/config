from django.urls import path
from .views import (
    dashboard, 
    account_statement
)






urlpatterns = [
    path("", dashboard, name="dashboard"),
    path("statement/", account_statement, name="account_statement"),

]