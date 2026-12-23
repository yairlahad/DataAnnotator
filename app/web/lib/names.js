// Image names as the review page shows them: without the parts every image of the collection shares.
import { S } from "./state.js";

export const stem = name => name.replace(/\.[^.]+$/, "");  // a file name without its extension
const PARTS = /[_\-. ]+/;  // what splits a file name into its parts

export function sameParts(names) {
  // The part positions that are the same in every name (e.g. "vid", the date, "C" in vid_260602_115341_C__f00000600),
  // when all names have the same number of parts; they say nothing about one image, so they are not shown.
  const split = names.map(n => stem(n).split(PARTS));
  if (!split.length || split.some(p => p.length !== split[0].length)) return new Set();
  return new Set(split[0].map((v, i) => i).filter(i => split.every(p => p[i] === split[0][i])));
}

export function shortName(name) {
  // The image's name without the parts every image shares, and numbers without their zero padding
  // (f00000700 -> f700); the full name if nothing is left.
  const parts = stem(name).split(PARTS).filter((v, i) => !S.sameParts.has(i)).map(p => p.replace(/^([a-z]*)0+(?=\d)/i, "$1"));
  return parts.join("_") || stem(name);
}
