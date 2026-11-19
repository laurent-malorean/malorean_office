// La recherche du wiki ne tient compte ni des majuscules ni des accents : le texte cherché et le texte lu sont ramenés
// à la même forme.

export const plain = (text) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
