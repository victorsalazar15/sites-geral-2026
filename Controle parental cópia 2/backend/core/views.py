from django.contrib.admin.views.decorators import staff_member_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render

from .forms import ChildDeviceRenameForm, GlobalSiteRuleForm, SiteRuleForm
from .models import ChildDevice, GlobalSiteRule, NotificationLog, SignatureConsent, SiteRule, SmsLog

# O painel web é só para o administrador (conta com is_staff=True). Contas
# criadas pelo app no cadastro/pareamento do aparelho nunca têm is_staff e por
# isso não conseguem entrar aqui, mesmo sabendo o próprio e-mail/senha.
staff_required = staff_member_required(login_url="login")


def _get_device(request, device_id):
    return get_object_or_404(ChildDevice, id=device_id)


def blocked_page(request):
    """Página pública mostrada pelo app Android quando redireciona a criança
    para longe de um site bloqueado."""
    domain = request.GET.get("domain", "")
    return render(request, "core/blocked.html", {"domain": domain})


@staff_required
def dashboard(request):
    devices = ChildDevice.objects.select_related("owner").all()
    global_rules = GlobalSiteRule.objects.all()
    return render(
        request, "core/dashboard.html", {"devices": devices, "global_rules": global_rules}
    )


@staff_required
def global_rule_add(request):
    if request.method == "POST":
        form = GlobalSiteRuleForm(request.POST)
        if form.is_valid():
            rule = form.save()
            _propagate_new_global_rule(rule)
            messages.success(request, "Regra geral criada e aplicada aos aparelhos que ainda não tinham esse domínio.")
            return redirect("dashboard")
    else:
        form = GlobalSiteRuleForm()
    return render(request, "core/global_rule_form.html", {"form": form, "editing": False})


@staff_required
def global_rule_edit(request, rule_id):
    rule = get_object_or_404(GlobalSiteRule, id=rule_id)
    if request.method == "POST":
        form = GlobalSiteRuleForm(request.POST, instance=rule)
        if form.is_valid():
            form.save()
            messages.success(request, "Regra geral atualizada.")
            return redirect("dashboard")
    else:
        form = GlobalSiteRuleForm(instance=rule)
    return render(request, "core/global_rule_form.html", {"form": form, "editing": True})


@staff_required
def global_rule_toggle(request, rule_id):
    rule = get_object_or_404(GlobalSiteRule, id=rule_id)
    if request.method == "POST":
        rule.is_active = not rule.is_active
        rule.save(update_fields=["is_active"])
    return redirect("dashboard")


@staff_required
def global_rule_delete(request, rule_id):
    rule = get_object_or_404(GlobalSiteRule, id=rule_id)
    if request.method == "POST":
        SiteRule.objects.filter(domain=rule.domain).delete()
        rule.delete()
        messages.success(request, "Regra geral removida — também removida de todos os aparelhos que a tinham.")
    return redirect("dashboard")


def _propagate_new_global_rule(global_rule):
    """Aplica uma regra geral recém-criada a todo aparelho que ainda não tem
    uma regra própria para o mesmo domínio — quem já tem fica como está."""
    existing_domains = set(
        SiteRule.objects.filter(domain=global_rule.domain).values_list("device_id", flat=True)
    )
    new_rules = [
        SiteRule(
            device=device,
            domain=global_rule.domain,
            rule_type=global_rule.rule_type,
            redirect_to=global_rule.redirect_to,
            is_active=global_rule.is_active,
        )
        for device in ChildDevice.objects.exclude(id__in=existing_domains)
    ]
    SiteRule.objects.bulk_create(new_rules)


@staff_required
def device_detail(request, device_id):
    device = _get_device(request, device_id)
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


@staff_required
def rule_add(request, device_id):
    device = _get_device(request, device_id)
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


@staff_required
def rule_edit(request, device_id, rule_id):
    device = _get_device(request, device_id)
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


@staff_required
def rule_toggle(request, device_id, rule_id):
    device = _get_device(request, device_id)
    rule = get_object_or_404(SiteRule, id=rule_id, device=device)
    if request.method == "POST":
        rule.is_active = not rule.is_active
        rule.save(update_fields=["is_active"])
    return redirect("device_detail", device_id=device.id)


@staff_required
def rule_delete(request, device_id, rule_id):
    device = _get_device(request, device_id)
    rule = get_object_or_404(SiteRule, id=rule_id, device=device)
    if request.method == "POST":
        rule.delete()
        messages.success(request, "Regra removida.")
    return redirect("device_detail", device_id=device.id)


@staff_required
def signature_list(request, device_id):
    device = _get_device(request, device_id)
    signatures = SignatureConsent.objects.filter(device=device).order_by("-signed_at")
    return render(
        request, "core/signature_list.html", {"device": device, "signatures": signatures}
    )


@staff_required
def signature_detail(request, device_id, signature_id):
    device = _get_device(request, device_id)
    signature = get_object_or_404(SignatureConsent, id=signature_id, device=device)
    return render(
        request, "core/signature_detail.html", {"device": device, "signature": signature}
    )


@staff_required
def sms_list(request, device_id):
    device = _get_device(request, device_id)
    logs = SmsLog.objects.filter(device=device)

    query = request.GET.get("q", "").strip()
    if query:
        logs = logs.filter(body__icontains=query) | logs.filter(sender__icontains=query)

    page = Paginator(logs, 30).get_page(request.GET.get("page"))
    return render(
        request, "core/sms_list.html", {"device": device, "page": page, "query": query}
    )


@staff_required
def notification_list(request, device_id):
    device = _get_device(request, device_id)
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
        group["occurrences"].append(log)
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
