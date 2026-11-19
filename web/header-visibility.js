// Barre de la page sur téléphone : quand la montrer pendant qu'on fait défiler la page (testé sans navigateur).

const TOP = 60; // près du haut de la page, la barre reste toujours visible
export const STEP = 8; // un mouvement plus petit (tremblement du doigt) ne change rien

// before, now : la position de défilement avant et maintenant ; visible : la barre l'est-elle déjà.
export function headerVisibility({ before, now, visible }) {
  if (now < TOP) return true;
  if (now - before > STEP) return false;
  if (before - now > STEP) return true;
  return visible;
}
