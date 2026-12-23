// SPDX-License-Identifier: Apache-2.0
const labels: Record<string, string> = { JHN: 'Jn', SNG: 'Cant', ACT: 'Act' };

export function chapterCitation(book: string, chapter: string, first: string, last: string) {
  return `${labels[book] ?? book} ${chapter}:${first}${first === last ? '' : `–${last}`}`;
}
