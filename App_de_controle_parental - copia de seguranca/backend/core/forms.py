from django import forms

from .models import ChildDevice, SiteRule


class ChildDeviceRenameForm(forms.ModelForm):
    class Meta:
        model = ChildDevice
        fields = ["name"]
        labels = {"name": "Nome do aparelho (ex: Celular do João)"}
        widgets = {"name": forms.TextInput(attrs={"class": "form-control form-control-sm w-auto d-inline-block"})}


class SiteRuleForm(forms.ModelForm):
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

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("rule_type") == SiteRule.REDIRECT and not cleaned.get("redirect_to"):
            self.add_error(
                "redirect_to", "Informe o domínio de destino para uma regra de redirecionamento."
            )
        return cleaned
