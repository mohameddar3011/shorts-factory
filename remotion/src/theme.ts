import {Easing} from 'remotion';

export type Theme = {
	name: string;
	accent: string; // active caption word, highlights, hero numbers
	accent2: string; // secondary highlights
	bgTop: string;
	bgBottom: string;
	glowA: string;
	glowB: string;
};

// One palette per video, chosen from a hash of the title (THEME_COUNT in render_video.py).
export const THEMES: Theme[] = [
	{name: 'electric', accent: '#FFD60A', accent2: '#00F5D4', bgTop: '#060A18', bgBottom: '#151B3D', glowA: '#3A0CA3', glowB: '#00B4D8'},
	{name: 'acid', accent: '#B8FF3C', accent2: '#FF4D9D', bgTop: '#08080D', bgBottom: '#1B1428', glowA: '#7B2CBF', glowB: '#2EC4B6'},
	{name: 'sunset', accent: '#FFB703', accent2: '#FF5D8F', bgTop: '#12071F', bgBottom: '#2B0F3A', glowA: '#9D4EDD', glowB: '#F72585'},
	{name: 'ice', accent: '#4CC9F0', accent2: '#F9C74F', bgTop: '#03111F', bgBottom: '#0B2540', glowA: '#4361EE', glowB: '#4CC9F0'},
];

export const getTheme = (index: number): Theme =>
	THEMES[((Math.round(index) % THEMES.length) + THEMES.length) % THEMES.length];

// Layout zones for 1080x1920. YouTube's Shorts UI covers the bottom ~480 px (title, channel,
// buttons) and the right ~140 px, so captions sit above y=1420 and content stays centred.
export const LAYOUT = {
	W: 1080,
	H: 1920,
	captionCenterY: 1250,
	safeBottom: 1420,
	sidePad: 70,
} as const;

export const EASE = {
	out: Easing.bezier(0.33, 1, 0.68, 1),
	inOut: Easing.bezier(0.37, 0, 0.63, 1),
	snap: Easing.bezier(0.16, 1, 0.3, 1),
} as const;

export const clamp01 = (v: number) => Math.max(0, Math.min(1, v));

export const normWord = (s: string) => s.toLowerCase().replace(/[^0-9a-z]/g, '');
