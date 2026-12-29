import {ESYA} from './esya';
import {INSAN} from './insan';
import type {NesneKaydi} from './ortak';

/** Bütün ortak nesneler: ad -> kayıt. Storyboard ve katalog buradan okur. */
export const NESNELER: Record<string, NesneKaydi> = {...INSAN, ...ESYA};
export * from './esya';
export * from './insan';
export * from './ortak';
