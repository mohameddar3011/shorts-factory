// Google Fonts, bundled and loaded by Remotion before the first frame renders.
import {loadFont as loadAnton} from '@remotion/google-fonts/Anton';
import {loadFont as loadInter} from '@remotion/google-fonts/Inter';
import {loadFont as loadMontserrat} from '@remotion/google-fonts/Montserrat';

/** Condensed display face for kinetic typography and hero numbers. */
export const FONT_DISPLAY = loadAnton('normal', {weights: ['400'], subsets: ['latin']}).fontFamily;
/** Heavy geometric face for Hormozi-style captions. */
export const FONT_CAPTION = loadMontserrat('normal', {weights: ['800', '900'], subsets: ['latin']}).fontFamily;
/** UI labels. */
export const FONT_UI = loadInter('normal', {weights: ['500', '700'], subsets: ['latin']}).fontFamily;
