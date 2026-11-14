// Pode adicionar máscara, uppercase automático, etc.
document.addEventListener('DOMContentLoaded', () => {
    const input = document.getElementById('code');
    if (input) {
        input.addEventListener('input', () => {
            input.value = input.value.toUpperCase().replace(/[^A-Z0-9]/g, '');
        });
    }
});