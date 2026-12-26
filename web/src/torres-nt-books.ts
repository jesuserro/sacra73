// SPDX-License-Identifier: Apache-2.0
// Read-only New Testament book codes shared by public reader links and the
// public Torres NT loader. This module does not import the approved NT dataset.
export const TORRES_NT_CODES = [
  'MAT', 'MRK', 'LUK', 'JHN', 'ACT', 'ROM', '1CO', '2CO', 'GAL', 'EPH', 'PHP', 'COL',
  '1TH', '2TH', '1TI', '2TI', 'TIT', 'PHM', 'HEB', 'JAS', '1PE', '2PE', '1JN', '2JN', '3JN', 'JUD', 'REV',
] as const;

export function isTorresNtBook(code: string): boolean {
  return (TORRES_NT_CODES as readonly string[]).includes(code);
}
