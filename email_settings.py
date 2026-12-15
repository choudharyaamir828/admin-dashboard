from django import forms
from django.conf import settings
from django.contrib import messages
from django.core.cache import cache
from django.db import DatabaseError
from django.shortcuts import redirect, render
from django.views.decorators.debug import sensitive_variables

from apps.contact.credentials import get_key, set_key
from apps.contact.models import NotificationSettings
from apps.contact.notifications import send_test


class KeyForm(forms.Form):
    api_key = forms.RegexField(
        regex=r"^re_[A-Za-z0-9_-]+$", max_length=256, min_length=16,
        widget=forms.PasswordInput(attrs={"autocomplete": "off", "placeholder": "re_…"}),
        error_messages={"invalid": "Enter a Resend API key starting with re_."},
    )
    password = forms.CharField(strip=False, widget=forms.PasswordInput(
        attrs={"autocomplete": "current-password"}))


@sensitive_variables()
def email_settings(request, ctx):
    profile = ctx["profile"]
    saved = NotificationSettings.objects.filter(profile=profile)
    try:
        updated = saved.values_list("updated_at", flat=True).first()
    except DatabaseError:
        return render(request, "studio/email.html", {**ctx, "storage_unavailable": True})

    action = request.POST.get("action")
    form = KeyForm()
    if request.method == "POST":
        if action == "test":
            if not cache.add(f"resend-test-{profile.pk}", True, timeout=30):
                messages.error(request, "Wait 30 seconds before sending another test.")
            elif send_test(profile):
                messages.success(request, "Resend accepted the test. Check your inbox and spam folder.")
            else:
                messages.error(request, "Test not confirmed. Check the key, sender domain and Resend logs.")
            return redirect("studio:section", "email")
        form = KeyForm(request.POST)
        if action == "remove":
            form.fields["api_key"].required = False
        if form.is_valid():
            if not request.user.check_password(form.cleaned_data["password"]):
                form.add_error("password", "Incorrect admin password.")
            elif action == "remove":
                saved.delete()
                messages.success(request, "Dashboard key removed. Revoke it in Resend if no longer needed.")
                return redirect("studio:section", "email")
            elif action == "save":
                set_key(profile, form.cleaned_data["api_key"])
                messages.success(request, "Key saved. Send a test email to verify it.")
                return redirect("studio:section", "email")
    ctx.update(form=form, has_saved=bool(updated), updated=updated, ready=bool(get_key(profile.pk)),
               fallback=bool(settings.RESEND_API_KEY), sender=settings.RESEND_FROM_EMAIL,
               sqlite=settings.DATABASES["default"]["ENGINE"].endswith("sqlite3"))
    return render(request, "studio/email.html", ctx)
