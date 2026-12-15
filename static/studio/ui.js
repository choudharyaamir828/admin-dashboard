const menu = document.querySelector('#menu')
function toggleMenu() {
  menu.setAttribute('aria-expanded', document.body.classList.toggle('open'))
}
menu?.addEventListener('click', toggleMenu)
document.querySelector('#shade')?.addEventListener('click', toggleMenu)
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && document.body.classList.contains('open')) toggleMenu()
})
const theme = document.querySelector('#theme')
function updateTheme() {
  theme?.querySelector('use').setAttribute('href', document.documentElement.dataset.theme === 'dark' ? '#Sun' : '#Moon')
}
updateTheme()
theme?.addEventListener('click', () => {
  const root = document.documentElement
  root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark'
  updateTheme()
  try { localStorage.setItem('studio-theme', root.dataset.theme) } catch {}
})
const reveal = document.querySelector('#reveal')
reveal?.addEventListener('click', () => {
  const password = document.querySelector('#id_password')
  const hidden = password.type === 'password'
  password.type = hidden ? 'text' : 'password'
  reveal.setAttribute('aria-label', hidden ? 'Hide password' : 'Show password')
  reveal.querySelector('use').setAttribute('href', hidden ? '#EyeOff' : '#Eye')
})
