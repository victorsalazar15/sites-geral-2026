from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render

from .forms import ChildDeviceRenameForm, SiteRuleForm
from .models import ChildDevice, NotificationLog, SiteRule, SmsLog


def _get_owned_device(request, device_id):
    return get_object_or_404(ChildDevice, id=device_id, owner=request.user)


def blocked_page(request):
    """Página pública mostrada pelo app Android quando redireciona a criança
    para longe de um site bloqueado."""
    domain = request.GET.get("domain", "")
    return render(request, "core/blocked.html", {"domain": domain})


@login_required
def dashboard(request):
    devices = request.user.devices.all()
    return render(request, "core/dashboard.html", {"devices": devices})


@login_required
def device_detail(request, device_id):
    device = _get_owned_device(request, device_id)
    rules = device.rules.all()

    if request.method == "POST":
        form = ChildDeviceRenameForm(request.POST, instance=device)
        if form.is_valid():
            form.save()
            messages.success(request, "Nome do aparelho atualizado.")
            return redirect("device_detail", device_id=device.id)
    else:
        form = ChildDeviceRenameForm(instance=device)

    return render(
        request, "core/device_detail.html", {"device": device, "rules": rules, "rename_form": form}
    )


@login_required
def rule_add(request, device_id):
    device = _get_owned_device(request, device_id)
    if request.method == "POST":
        form = SiteRuleForm(request.POST)
        if form.is_valid():
            rule = form.save(commit=False)
            rule.device = device
            rule.save()
            messages.success(request, "Regra criada.")
            return redirect("device_detail", device_id=device.id)
    else:
        form = SiteRuleForm()
    return render(
        request, "core/rule_form.html", {"form": form, "device": device, "editing": False}
    )


@login_required
def rule_edit(request, device_id, rule_id):
    device = _get_owned_device(request, device_id)
    rule = get_object_or_404(SiteRule, id=rule_id, device=device)
    if request.method == "POST":
        form = SiteRuleForm(request.POST, instance=rule)
        if form.is_valid():
            form.save()
            messages.success(request, "Regra atualizada.")
            return redirect("device_detail", device_id=device.id)
    else:
        form = SiteRuleForm(instance=rule)
    return render(
        request, "core/rule_form.html", {"form": form, "device": device, "editing": True}
    )


@login_required
def rule_delete(request, device_id, rule_id):
    device = _get_owned_device(request, device_id)
    rule = get_object_or_404(SiteRule, id=rule_id, device=device)
    if request.method == "POST":
        rule.delete()
        messages.success(request, "Regra removida.")
    return redirect("device_detail", device_id=device.id)


@login_required
def sms_list(request, device_id):
    device = _get_owned_device(request, device_id)
    logs = SmsLog.objects.filter(device=device)

    query = request.GET.get("q", "").strip()
    if query:
        logs = logs.filter(body__icontains=query) | logs.filter(sender__icontains=query)

    page = Paginator(logs, 30).get_page(request.GET.get("page"))
    return render(
        request, "core/sms_list.html", {"device": device, "page": page, "query": query}
    )


@login_required
def notification_list(request, device_id):
    device = _get_owned_device(request, device_id)
    logs = NotificationLog.objects.filter(device=device)

    query = request.GET.get("q", "").strip()
    if query:
        logs = (
            logs.filter(text__icontains=query)
            | logs.filter(title__icontains=query)
            | logs.filter(source_app__icontains=query)
            | logs.filter(sub_text__icontains=query)
        )

    # Agrupa notificações idênticas (mesmo app/título/texto) que chegaram
    # várias vezes — o app de origem costuma reenviar a mesma notificação ao
    # atualizá-la, o que só criaria ruído se mostrado linha por linha.
    groups = []
    groups_by_key = {}
    for log in logs.order_by("-posted_at")[:2000]:
        key = (log.source_app, log.title, log.text)
        group = groups_by_key.get(key)
        if group is None:
            group = {
                "source_app": log.source_app,
                "title": log.title,
                "text": log.text,
                "sub_text": log.sub_text,
                "latest": log.posted_at,
                "occurrences": [],
            }
            groups_by_key[key] = group
            groups.append(group)
        group["occurrences"].append(log.posted_at)
        if log.sub_text and not group["sub_text"]:
            group["sub_text"] = log.sub_text

    for group in groups:
        group["count"] = len(group["occurrences"])

    page = Paginator(groups, 30).get_page(request.GET.get("page"))
    return render(
        request,
        "core/notification_list.html",
        {"device": device, "page": page, "query": query},
    )
