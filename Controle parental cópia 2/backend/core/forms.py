from django import forms

from .models import ChildDevice, GlobalSiteRule, SiteRule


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
        fields = ["domain", "rule_type", "redirect_to", "is_active"]
        labels = {
            "domain": "Domínio (ex: exemplo.com)",
            "rule_type": "Ação",
            "redirect_to": "Redirecionar para (ex: outrosite.com)",
            "is_active": "Ativa",
        }
        widgets = {
            "domain": forms.TextInput(attrs={"class": "form-control"}),
            "rule_type": forms.Select(attrs={"class": "form-select"}),
            "redirect_to": forms.TextInput(attrs={"class": "form-control"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }


class GlobalSiteRuleForm(_RedirectRuleFormMixin, forms.ModelForm):
    class Meta:
        model = GlobalSiteRule
        fields = ["domain", "rule_type", "redirect_to", "is_active"]
        labels = {
            "domain": "Domínio (ex: exemplo.com)",
            "rule_type": "Ação",
            "redirect_to": "Redirecionar para (ex: outrosite.com)",
            "is_active": "Ativa",
        }
        widgets = {
            "domain": forms.TextInput(attrs={"class": "form-control"}),
            "rule_type": forms.Select(attrs={"class": "form-select"}),
            "redirect_to": forms.TextInput(attrs={"class": "form-control"}),
            "is_active": forms.CheckboxInput(attrs={"class": "form-check-input"}),
        }
