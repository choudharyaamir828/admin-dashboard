from django import forms
from django.contrib.admin.forms import AdminAuthenticationForm
from django.core.exceptions import ValidationError

from apps.about.models import Profile
from apps.projects.models import Project, ProjectImage, TechStack
from apps.skills.models import Skill, SkillCategory


class LoginForm(AdminAuthenticationForm):
    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not user.is_superuser:
            raise self.get_invalid_login_error()


class ContentForm(forms.ModelForm):
    def clean(self):
        data = super().clean()
        for name, upload in self.files.items():
            if name not in data or not isinstance(self.fields[name], forms.FileField):
                continue
            if upload.size > 5 * 1024 * 1024:
                self.add_error(name, "Use a file under 5 MB.")
                continue
            if name == "resume":
                valid = upload.name.lower().endswith(".pdf") and upload.read(5) == b"%PDF-"
                upload.seek(0)
                if not valid:
                    self.add_error(name, "Upload a PDF resume.")
            else:
                formats = {"JPEG": ("jpg", "jpeg"), "PNG": ("png",), "WEBP": ("webp",)}
                if upload.name.lower().split(".")[-1] not in formats.get(data[name].image.format, ()):
                    self.add_error(name, "Use a JPEG, PNG or WebP image.")
        return data


class ProfileForm(ContentForm):
    class Meta:
        model = Profile
        fields = ("full_name", "title", "bio", "email", "location", "profile_image",
                  "resume", "github_url", "linkedin_url", "instagram_url")
        labels = {"title": "Professional title", "resume": "Resume (PDF)"}


class ProjectForm(ContentForm):
    class Meta:
        model = Project
        fields = ("title", "order", "short_description", "description", "featured_image",
                  "live_url", "github_url", "tech_stack", "is_featured")
        widgets = {"tech_stack": forms.CheckboxSelectMultiple()}
        labels = {"is_featured": "Feature on homepage", "order": "Display order"}


class CategoryForm(forms.ModelForm):
    class Meta:
        model = SkillCategory
        fields = ("name", "order")

    def clean_name(self):
        name = self.cleaned_data["name"]
        if self.instance.profile.skill_categories.exclude(pk=self.instance.pk).filter(name__iexact=name).exists():
            raise ValidationError("This category already exists.")
        return name


class SkillForm(forms.ModelForm):
    class Meta:
        model = Skill
        fields = ("name", "category", "proficiency", "icon")
        labels = {"proficiency": "Proficiency (%)"}
        widgets = {"proficiency": forms.NumberInput(attrs={"min": 0, "max": 100})}


class ImageForm(ContentForm):
    class Meta:
        model = ProjectImage
        fields = ("project", "image", "caption")


class TechnologyForm(forms.ModelForm):
    class Meta:
        model = TechStack
        fields = ("name", "category", "icon")
