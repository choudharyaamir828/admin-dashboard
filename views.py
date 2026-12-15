from decouple import config
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import user_passes_test
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from apps.about.models import Profile
from apps.contact.notifications import notify_owner
from apps.contact.credentials import get_key
from .email_settings import email_settings
from apps.projects.models import ProjectImage, TechStack
from apps.skills.models import Skill
from .forms import CategoryForm, ImageForm, ProfileForm, ProjectForm, SkillForm, TechnologyForm

SECTIONS = {
    "overview": ("Overview", "LayoutDashboard", None),
    "profile": ("Profile", "UserRound", ProfileForm),
    "projects": ("Projects", "FolderKanban", ProjectForm),
    "skills": ("Skills", "CodeXml", SkillForm),
    "inbox": ("Inbox", "Mail", None),
    "categories": ("Categories", "Layers", CategoryForm),
    "gallery": ("Gallery", "Image", ImageForm),
    "technologies": ("Technologies", "Boxes", TechnologyForm),
    "email": ("Email settings", "Settings2", None),
}


@sensitive_post_parameters("api_key", "password")
@never_cache
@user_passes_test(lambda user: user.is_active and user.is_staff and user.is_superuser,
                  login_url="studio:login")
@require_http_methods(["GET", "POST"])
def dashboard(request, section="overview", action=None, pk=None):
    if section not in SECTIONS:
        raise Http404
    profile = get_object_or_404(Profile, username=config("DASHBOARD_PROFILE", default="aamir-khan"))
    projects = profile.projects.prefetch_related("tech_stack")
    categories = profile.skill_categories.annotate(total=Count("skills"))
    skills = Skill.objects.filter(category__profile=profile).select_related("category")
    inbox = profile.contact_messages.all()
    unread = inbox.filter(is_read=False).count()
    rows = {
        "projects": projects, "skills": skills, "inbox": inbox, "categories": categories,
        "gallery": ProjectImage.objects.filter(project__owner=profile).select_related("project"),
        "technologies": TechStack.objects.all(),
    }
    title, icon, form_class = SECTIONS[section]
    ctx = dict(profile=profile, section=section, title=title, icon=icon, unread=unread,
               library=[(k, v[0], v[1]) for k, v in list(SECTIONS.items())[5:]],
               navigation=list(SECTIONS.items())[:5], local=settings.DEBUG,
               site=config("PORTFOLIO_URL", default="http://localhost:5173" if settings.DEBUG
                           else "https://aamir-choudhary-portfolio.vercel.app"))
    if section == "email" and action is None:
        return email_settings(request, ctx)
    if section == "overview" and action is None:
        ctx.update(projects=projects.order_by("-updated_at")[:5], categories=categories,
                   recent=inbox[:4], project_count=projects.count(), skill_count=skills.count(),
                   featured=projects.filter(is_featured=True).count(), inbox_count=inbox.count())
        return render(request, "studio/overview.html", ctx)

    if section == "profile" and action is None:
        obj = profile
    elif section in rows:
        items = rows[section]
        ctx["singular"] = items.model._meta.verbose_name.capitalize()
        if action is None:
            query = request.GET.get("q", "").strip()
            if query:
                lookup = {"projects": "title", "gallery": "caption"}.get(section, "name")
                condition = Q(**{lookup + "__icontains": query})
                if section == "inbox":
                    condition |= Q(subject__icontains=query) | Q(email__icontains=query)
                items = items.filter(condition)
            if section == "inbox" and request.GET.get("unread"):
                items = items.filter(is_read=False)
            return render(request, "studio/list.html", {**ctx, "items": items, "q": query})
        if action == "new":
            if not form_class:
                raise Http404
            obj = items.model()
            if section == "projects":
                obj.owner = profile
            elif section == "categories":
                obj.profile = profile
        else:
            obj = get_object_or_404(items, pk=pk)
    else:
        raise Http404

    ctx.update(obj=obj, action=action)
    if action == "delete":
        blocked = ((section == "categories" and obj.skills.exists()) or
                   (section == "technologies" and obj.projects.exists()))
        if request.method == "POST" and not blocked:
            obj.delete()
            messages.success(request, "Deleted successfully.")
            return redirect("studio:section", section)
        return render(request, "studio/delete.html", {**ctx, "blocked": blocked})
    if section == "inbox":
        ctx["resend_configured"] = bool(get_key(profile.pk))
        if request.method == "POST" and request.POST.get("action") == "notify":
            if obj.recipient_email != profile.email:
                messages.error(request, "The saved recipient differs from your profile email.")
            elif notify_owner(obj):
                messages.success(request, "Notification accepted by the email provider.")
            else:
                messages.error(request, "Notification not confirmed. Check Resend settings and logs.")
            return redirect("studio:edit", section, pk)
        if request.method == "POST":
            obj.is_read = not obj.is_read
            obj.save(update_fields=["is_read", "updated_at"])
            return redirect("studio:section", section)
        return render(request, "studio/message.html", ctx)

    form = form_class(request.POST if request.method == "POST" else None,
                      request.FILES or None, instance=obj)
    if section == "skills":
        form.fields["category"].queryset = categories
        form.fields["category"].label_from_instance = lambda category: category.name
    elif section == "gallery":
        form.fields["project"].queryset = projects
        form.fields["project"].label_from_instance = lambda project: project.title
    if form.is_valid():
        form.save()
        messages.success(request, "Changes saved.")
        return redirect("studio:section", section)
    return render(request, "studio/form.html", {**ctx, "form": form})
