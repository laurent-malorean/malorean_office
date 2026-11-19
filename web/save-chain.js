// Enregistrer à chaque geste (le panneau d'une action du CRM) : un enregistrement à la fois, dans l'ordre (chacun part
// avec la version rendue par le précédent), et rien d'envoyé si le corps n'a pas changé depuis le dernier envoi.
//
// save(corps) rend true si c'est enregistré ; initial : le corps tel qu'il est déjà enregistré. commit(corps) rend la
// fin de l'enregistrement (ou du précédent, s'il n'y a rien à envoyer).

export function saveChain(save, initial) {
  let last = JSON.stringify(initial);
  let chain = Promise.resolve();
  return (body) => {
    const key = JSON.stringify(body);
    if (key === last) return chain;
    last = key;
    chain = chain.then(() => save(body)).then((ok) => {
      if (!ok && last === key) last = null; // refusé : le même corps se renverra au geste suivant
    });
    return chain;
  };
}
