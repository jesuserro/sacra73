// SPDX-License-Identifier: Apache-2.0
export type AtlasKind = 'person' | 'event' | 'place';

export const atlasLandings = {
  person: '/atlas/personajes/',
  event: '/atlas/acontecimientos/',
  place: '/atlas/lugares/',
} as const;

export const atlasLandingLabels = {
  person: 'Personajes bíblicos',
  event: 'Acontecimientos bíblicos',
  place: 'Lugares bíblicos',
} as const;

export function atlasFicha(kind: AtlasKind, id: string) {
  return atlasLandings[kind] + id + '/';
}
