/** Follows the system until the customer chooses. Runs before the page is drawn (layout.tsx). */
export const THEME_SCRIPT = `try{var t=localStorage.getItem("theme");if(t==="light"||t==="dark")document.documentElement.dataset.theme=t}catch(e){}`;
