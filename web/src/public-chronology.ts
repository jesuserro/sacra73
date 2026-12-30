// SPDX-License-Identifier: Apache-2.0
import scope from '../../releases/v0.13.3-chronology-scope.json';
import { segments, validateChronology } from './chronology';
import { pinnedBytes } from './profile';
import { groups } from './public-events';

export const events = groups.flatMap(group => group.events);
export const assertions = validateChronology(
  pinnedBytes('S73_PUBLIC_CHRONOLOGY').toString('utf8'),
  scope.proposal_sha256, new Set(events.map(event => event.id)),
);
export const of = (id: string) => assertions.filter(row => row.event_id === id);
export const undated = events.filter(event => of(event.id).length === 0);
export const dated = events.length - undated.length;
export const timeline = segments(assertions);
export const titles = new Map(events.map(event => [event.id, event.title]));
