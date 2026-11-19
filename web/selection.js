// Une sélection cumulable (des projets cochés, des tags cochés) : un ensemble de valeurs.

// L'ensemble avec la valeur cochée si elle ne l'était pas, décochée sinon. L'ensemble d'origine ne change pas.
export function toggled(selected, value) {
  const next = new Set(selected);
  if (!next.delete(value)) next.add(value);
  return next;
}
