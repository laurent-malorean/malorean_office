// Confirmation par saisie : le mot demandé est accepté sans tenir compte de la casse ni des espaces autour.

export function typedWord(typed, word) {
  return typed.trim().toLowerCase() === word.toLowerCase();
}
