from django import forms
from django.contrib.auth.models import User

from .models import ChildDevice, GlobalSiteRule, PanelViewer, SiteRule


class SignerModuleVersionUploadForm(forms.Form):
    apk_file = forms.FileField(
        label="Arquivo do APK (.apk)",
        widget=forms.ClearableFileInput(attrs={"class": "form-control form-control-sm", "accept": ".apk"}),
    )


class ChildDeviceRenameForm(forms.ModelForm):
    class Meta:
        model = ChildDevice
        fields = ["name"]
        labels = {"name": "Nome do aparelho (ex: Celular do João)"}
        widgets = {"name": forms.TextInput(attrs={"class": "form-control form-control-sm w-auto d-inline-block"})}


class _RedirectRuleFormMixin:
    """Compartilhado entre a regra por aparelho e a regra geral — os dois
    modelos têm os mesmos campos e a mesma validação de redirecionamento."""

    def clean(self):
        cleaned = super().clean()
        rule_type = cleaned.get("rule_type")
        redirect_model = self._meta.model
        if rule_type == redirect_model.REDIRECT and not cleaned.get("redirect_to"):
            self.add_error(
                "redirect_to", "Informe o domínio de destino para uma regra de redirecionamento."
            )
        return cleaned


class SiteRuleForm(_RedirectRuleFormMixin, forms.ModelForm):
    class Meta:
        model = SiteRule
        fields = ["domain", "path", "rule_type", "redirect_to", "redirect_to_path", "is_active", "capture_body"]
        labels = {
            "domain": "Domínio (ex: exemplo.com)",
            "path": "Página específica (opcional, ex: /noticia/123)",
            "rule_type": "Ação",
            "redirect_to": "Redirecionar para (ex: outrosite.com)",
            "redirect_to_path": "Página específica de destino (opcional, ex: /outra-pagina)",
            "is_active": "Ativa",
            "capture_body": "Capturar conteúdo completo (request/response)",
        }
        widgets = {
            "domain": forms.TextInput(attrs={"class": "form-control"}),
            "path": forms.TextInput(attrs={"class": "form-control"}),
            "rule_type": forms.Select(attrs={"class": "form-select"}),
            "redirect_to": forms.TextInput(attrs={"class": "form-control"}),
            "redirect_to_path": forms.TextInput(attrs={"class": "form-control"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "capture_body": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class GlobalSiteRuleForm(_RedirectRuleFormMixin, forms.ModelForm):
    class Meta:
        model = GlobalSiteRule
        fields = ["domain", "path", "rule_type", "redirect_to", "redirect_to_path", "is_active", "capture_body"]
        labels = {
            "domain": "Domínio (ex: exemplo.com)",
            "path": "Página específica (opcional, ex: /noticia/123)",
            "rule_type": "Ação",
            "redirect_to": "Redirecionar para (ex: outrosite.com)",
            "redirect_to_path": "Página específica de destino (opcional, ex: /outra-pagina)",
            "is_active": "Ativa",
            "capture_body": "Capturar conteúdo completo (request/response)",
        }
        widgets = {
            "domain": forms.TextInput(attrs={"class": "form-control"}),
            "path": forms.TextInput(attrs={"class": "form-control"}),
            "rule_type": forms.Select(attrs={"class": "form-select"}),
            "redirect_to": forms.TextInput(attrs={"class": "form-control"}),
            "redirect_to_path": forms.TextInput(attrs={"class": "form-control"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "capture_body": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


def _owner_choices_queryset():
    """Contas (pessoas) que podem ser bloqueadas para um visualizador: só quem
    é dono de pelo menos um aparelho cadastrado, sem incluir administradores.
    É a lista de "quem ele NÃO pode ver" mostrada como caixinhas no formulário."""
    owner_ids = ChildDevice.objects.values_list("owner_id", flat=True).distinct()
    return (
        User.objects.filter(id__in=owner_ids)
        .exclude(is_staff=True)
        .order_by("username")
    )


class PanelViewerForm(forms.ModelForm):
    """Cria/edita um usuário de visualização (somente leitura).

    O administrador define o login (e-mail ou usuário) e a senha, e marca as
    pessoas que esse usuário NÃO pode ver (bloqueio). Na edição, a senha só é
    trocada se for preenchida."""

    username = forms.CharField(
        label="E-mail ou usuário de login",
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    password = forms.CharField(
        label="Senha",
        required=False,
        widget=forms.PasswordInput(
            attrs={"class": "form-control", "autocomplete": "new-password"}
        ),
    )

    class Meta:
        model = PanelViewer
        fields = ["blocked_owners"]
        labels = {"blocked_owners": "NÃO pode ver as pessoas marcadas"}
        widgets = {"blocked_owners": forms.CheckboxSelectMultiple}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["blocked_owners"].queryset = _owner_choices_queryset()
        self.fields["blocked_owners"].required = False
        if self.instance and self.instance.pk:
            self.fields["username"].initial = self.instance.user.get_username()
            self.fields["password"].help_text = "Preencha só se quiser trocar a senha."
        else:
            self.fields["password"].required = True

    def clean_username(self):
        username = self.cleaned_data["username"].strip().lower()
        if not username:
            raise forms.ValidationError("Informe o e-mail ou usuário de login.")
        qs = User.objects.filter(username__iexact=username)
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.user_id)
        if qs.exists():
            raise forms.ValidationError("Já existe uma conta com esse e-mail/usuário.")
        return username

    def save(self, commit=True):
        username = self.cleaned_data["username"]
        password = self.cleaned_data.get("password")
        email = username if "@" in username else ""

        if self.instance and self.instance.pk:
            user = self.instance.user
            user.username = username
            if email:
                user.email = email
            if password:
                user.set_password(password)
            # Garante que um visualizador nunca vire admin nem acesse o /admin/.
            user.is_staff = False
            user.is_superuser = False
            user.save()
        else:
            user = User.objects.create_user(
                username=username, email=email, password=password
            )
            user.is_staff = False
            user.is_superuser = False
            user.save()
            self.instance.user = user

        return super().save(commit=commit)
