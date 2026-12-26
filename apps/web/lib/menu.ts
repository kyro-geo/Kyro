/** The side menu stays folded or open as the customer left it. Runs before the page is drawn. */
export const MENU_SCRIPT = `;try{if(localStorage.getItem("menu")==="folded")document.documentElement.dataset.menu="folded"}catch(e){}`;
