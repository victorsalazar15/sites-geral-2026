document.addEventListener('DOMContentLoaded', () => {
    const temaBtn = document.getElementById('temaBtn');
    if (temaBtn) {
        temaBtn.addEventListener('click', () => {
            document.body.classList.toggle('light');
        });
    }
});
