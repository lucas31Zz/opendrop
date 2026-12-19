// Release notes shown once per version, in the app's own language.
// The pre-1.0 desktop shipped the same popup from a hand-written
// note file beside the changelog (its first line naming the version it
// described); here the copy for 1.0.0 was reviewed with the
// implementation plan and lives next to its version constant.
import type { Lang } from "./strings";

/** The version this note belongs to - must equal tauri.conf.json. */
export const WHATSNEW_VERSION = "1.0.11";

/** localStorage key: written once the note has been dismissed for `v`. */
export const whatsnewKey = (v: string) => `opendrop-whatsnew-${v}`;

export const WHATSNEW_TITLE: Record<Lang, string> = {
  fr: "Quoi de neuf dans OpenDrop 1.0.11",
  en: "What's new in OpenDrop 1.0.11",
};

export const WHATSNEW: Record<Lang, string[]> = {
  fr: [
    "Refonte « warm minimal » de l'app de bureau : palette crème et terracotta, titres serif, cartes douces et animations dans les deux thèmes.",
    "La fenêtre s'adapte au plein écran : la fiche serveur occupe toute la hauteur, le QR et les textes grandissent, la barre des fichiers tient sur une ligne et les Paramètres s'agrandissent avec leur propre pied.",
    "Les Paramètres passent dans l'en-tête et Démarrer / Arrêter le serveur en bas de la fiche serveur ; la capsule flottante disparaît.",
    "Nouvelle icône d'application : la tuile sombre avec la flèche d'upload terracotta, du bureau au favicon.",
  ],
  en: [
    "Warm-minimal redesign of the desktop app: cream and terracotta palette, serif titles, softer cards and animations in both themes.",
    "The window adapts to full screen: the server sheet fills the height, the QR code and type scale up, the files toolbar fits on one row and Settings grows with its own footer.",
    "Settings moved to the header and Start/Stop server to the bottom of the server sheet; the floating capsule is gone.",
    "New app icon: the dark tile with the terracotta upload glyph, from desktop to favicon.",
  ],
};

/** The single button that closes the note for good (it writes the key). */
export const WHATSNEW_ACTION: Record<Lang, string> = {
  fr: "J'ai compris",
  en: "Got it",
};
