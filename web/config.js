// Les listes du wiki données par le serveur (/api/config) : couleurs des canevas, types de callout. L'interface les lit
// au lieu de les recopier ; seuls leurs libellés et leurs icônes, de l'affichage, sont ici et dans les écrans.

export const config = { colors: [], calloutKinds: [] };

let loaded = null;

// Lue une fois, au premier affichage (après la connexion).
export function loadConfig(api) {
  loaded ??= api("/config").then((answer) => {
    config.colors = answer.colors;
    config.calloutKinds = answer.callout_kinds;
  }).catch((error) => {
    loaded = null; // réessayée au prochain affichage
    throw error;
  });
  return loaded;
}

// Le libellé d'une couleur : son nom avec une majuscule (« rouge » → « Rouge »).
export const colorLabel = (color) => color.charAt(0).toUpperCase() + color.slice(1);
