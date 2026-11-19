// Pièces jointes : une image se reconnaît à son extension, comme côté serveur.
import { test } from "node:test";
import assert from "node:assert/strict";
import { isImage } from "../../web/attachments.js";

test("les images PNG, JPEG, GIF, WebP et SVG, quelle que soit la casse", () => {
  for (const path of ["a/photo.png", "Photo.JPG", "a.jpeg", "anim.gif", "x.webp", "schéma.svg", "c.PNG"]) {
    assert.equal(isImage(path), true, path);
  }
});

test("les autres fichiers ne sont pas des images", () => {
  for (const path of ["rapport.pdf", "tableau.xlsx", "png", "a/.png", "photo.png.zip"]) {
    assert.equal(isImage(path), false, path);
  }
});
