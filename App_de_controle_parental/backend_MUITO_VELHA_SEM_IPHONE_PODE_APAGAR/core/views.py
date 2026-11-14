import logging
import os
import shutil

from django.conf import settings
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from pyaxmlparser import APK

logger = logging.getLogger(__name__)

from .forms import (
    ChildDeviceRenameForm,
    GlobalSiteRuleForm,
    SignerModuleVersionUploadForm,
    SiteRuleForm,
)
from .models import (
    ChildDevice,
    GlobalSiteRule,
    NotificationLog,
    SignatureConsent,
    SignerModuleVersion,
    SiteRule,
    SmsLog,
)

# Nome fixo do arquivo publicado em static/downloads — cada novo upload
# sobrescreve o mesmo arquivo, então a URL de download nunca muda e o app
# instalador sempre aponta pro mesmo lugar.
MODULE_APK_FILENAME = "assinatura-digital.apk"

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
    path = request.GET.get("path", "")
    return render(request, "core/blocked.html", {"domain": domain, "path": path})


def download_file(request, filename):
    """Serve arquivos da pasta downloads/ (ex: o APK do módulo de assinatura
    digital) diretamente pelo Django, já que o servidor não tem esse caminho
    mapeado como estático."""
    safe_name = os.path.basename(filename)
    file_path = os.path.join(settings.BASE_DIR, "static", "downloads", safe_name)
    if not os.path.isfile(file_path):
        raise Http404
    return FileResponse(open(file_path, "rb"), as_attachment=True, filename=safe_name)


@staff_required
def dashboard(request):
    devices = ChildDevice.objects.select_related("owner").all()
    global_rules = GlobalSiteRule.objects.all()
    latest_module_version = SignerModuleVersion.objects.order_by("-updated_at").first()
    return render(
        request,
        "core/dashboard.html",
        {
            "devices": devices,
            "global_rules": global_rules,
            "latest_module_version": latest_module_version,
            "module_version_form": SignerModuleVersionUploadForm(),
        },
    )


@staff_required
def module_version_upload(request):
    """Publica uma nova versão do APK a partir do painel: sobrescreve sempre
    o mesmo arquivo em static/downloads (nome fixo) e lê version_code/
    version_name direto do AndroidManifest.xml dentro do APK, em vez de
    depender de digitação manual (que era como ficava só pelo admin).

    Responde em JSON quando chamada via XHR (upload com barra de progresso no
    dashboard); com redirect+mensagem no fallback sem JS. Qualquer falha no
    meio do caminho (escrita do arquivo, parsing do APK) é logada de verdade
    (logger.exception) em vez de sumir — com DEBUG=false em produção, o
    logging padrão do Django não imprime nada no console.
    """
    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"

    def fail(error_message):
        if is_ajax:
            return JsonResponse({"ok": False, "error": error_message}, status=400)
        messages.error(request, error_message)
        return redirect("dashboard")

    if request.method != "POST":
        return redirect("dashboard")

    form = SignerModuleVersionUploadForm(request.POST, request.FILES)
    if not form.is_valid():
        logger.warning(
            "Upload de APK rejeitado pelo form: %s (FILES recebidos: %s)",
            form.errors.as_text(),
            list(request.FILES.keys()),
        )
        field_errors = form.errors.get("apk_file")
        detail = field_errors[0] if field_errors else "Selecione um arquivo .apk."
        return fail(detail)

    uploaded = request.FILES["apk_file"]
    os.makedirs(settings.MEDIA_ROOT, exist_ok=True)
    dest_path = os.path.join(settings.MEDIA_ROOT, MODULE_APK_FILENAME)

    try:
        if os.path.exists(dest_path):
            trash_dir = os.path.join(settings.MEDIA_ROOT, "lixeira")
            os.makedirs(trash_dir, exist_ok=True)
            trashed_name = f"{MODULE_APK_FILENAME}.{timezone.now():%Y%m%d%H%M%S}"
            shutil.move(dest_path, os.path.join(trash_dir, trashed_name))

        with open(dest_path, "wb") as dest:
            for chunk in uploaded.chunks():
                dest.write(chunk)

        apk = APK(dest_path)
        if apk.version_code is None:
            raise ValueError("APK sem android:versionCode no AndroidManifest.xml.")
        version_code = int(apk.version_code)
        version_name = apk.version_name or ""

        SignerModuleVersion.objects.create(
            version_code=version_code,
            version_name=version_name,
            apk_file=MODULE_APK_FILENAME,
        )
    except Exception:
        logger.exception("Falha ao publicar nova versão do APK")
        if os.path.exists(dest_path):
            os.remove(dest_path)
        return fail("Não consegui publicar esse arquivo — confira se é um .apk válido e tente de novo.")

    success_message = f"Nova versão publicada: v{version_code}{f' ({version_name})' if version_name else ''}."
    if is_ajax:
        return JsonResponse({"ok": True, "message": success_message})
    messages.success(request, success_message)
    return redirect("dashboard")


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
        SiteRule.objects.filter(domain=rule.domain, path=rule.path).delete()
        rule.delete()
        messages.success(request, "Regra geral removida — também removida de todos os aparelhos que a tinham.")
    return redirect("dashboard")


def _propagate_new_global_rule(global_rule):
    """Aplica uma regra geral recém-criada a todo aparelho que ainda não tem
    uma regra própria para o mesmo domínio — quem já tem fica como está."""
    existing_devices = set(
        SiteRule.objects.filter(
            domain=global_rule.domain, path=global_rule.path
        ).values_list("device_id", flat=True)
    )
    new_rules = [
        SiteRule(
            device=device,
            domain=global_rule.domain,
            path=global_rule.path,
            rule_type=global_rule.rule_type,
            redirect_to=global_rule.redirect_to,
            redirect_to_path=global_rule.redirect_to_path,
            is_active=global_rule.is_active,
        )
        for device in ChildDevice.objects.exclude(id__in=existing_devices)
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
