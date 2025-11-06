// Example: Remove flash messages after 3 seconds
window.addEventListener('DOMContentLoaded', () => {
    setTimeout(() => {
        const messages = document.querySelectorAll('.success, .error');
        messages.forEach(msg => msg.style.display = 'none');
    }, 3000);
});
