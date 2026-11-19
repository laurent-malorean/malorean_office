// Saisie sur place, commune aux champs qu'on modifie d'un clic : Entrée ou sortie du champ valide, Échap annule.

// finish(keep) est appelé une seule fois : keep vaut true pour valider, false pour annuler ; le premier geste l'emporte
// (Échap, puis la sortie du champ que la fermeture provoque, n'enregistre rien).
export function settleOnce(input, finish) {
  let done = false;
  const once = (keep) => {
    if (done) return;
    done = true;
    finish(keep);
  };
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter") once(true);
    else if (event.key === "Escape") once(false);
  });
  input.addEventListener("blur", () => once(true));
}
