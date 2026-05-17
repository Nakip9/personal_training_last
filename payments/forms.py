from django import forms

class MockPaymentForm(forms.Form):
    card_number = forms.CharField(label="Card Number", max_length=16, min_length=16, widget=forms.TextInput(attrs={'placeholder': '1234 5678 1234 5678'}))
    expiry_date = forms.CharField(label="Expiry Date", max_length=5, widget=forms.TextInput(attrs={'placeholder': 'MM/YY'}))
    cvv = forms.CharField(label="CVV", max_length=3, widget=forms.PasswordInput(attrs={'placeholder': '123'}))
    cardholder_name = forms.CharField(label="Cardholder Name", max_length=100, widget=forms.TextInput(attrs={'placeholder': 'John Doe'}))
