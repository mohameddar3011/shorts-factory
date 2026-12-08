import type {Scene, ShortProps, Word} from './types';

// Default props: a 12-second, media-free demo so `npm run studio`, `npm run test:still` and
// `npm run test:clip` work without running the Python pipeline first.

const timed = (text: string, start: number, perWord = 0.3): Word[] =>
	text.split(/\s+/).map((w, i) => ({
		text: w.replace(/[^\w'-]/g, ''),
		start: +(start + i * perWord).toFixed(2),
		end: +(start + i * perWord + perWord * 0.85).toFixed(2),
	}));

const scenes: Scene[] = [
	{
		index: 0, visualType: 'remotion_typography', start: 0, end: 2.6,
		narration: 'Your phone out-computes the Apollo 11 computer.',
		onScreenText: 'Your phone beats APOLLO', emphasis: 'APOLLO', clip: null, stat: null,
	},
	{
		index: 1, visualType: 'remotion_chart', start: 2.6, end: 6.0,
		narration: 'The Apollo Guidance Computer ran at about one megahertz.',
		onScreenText: 'Apollo guidance computer', emphasis: 'Apollo', clip: null,
		stat: {value: 1.024, prefix: '', suffix: ' MHz', label: 'clock speed in 1969', decimals: 3, bars: []},
	},
	{
		index: 2, visualType: 'remotion_chart', start: 6.0, end: 9.2,
		narration: 'It had just four kilobytes of erasable memory.',
		onScreenText: 'Memory compared', emphasis: 'Memory', clip: null,
		stat: {
			value: 4, prefix: '', suffix: ' KB', label: 'of erasable memory', decimals: 0,
			bars: [
				{label: 'Erasable memory (RAM)', value: 4},
				{label: 'Fixed memory (ROM)', value: 72},
			],
		},
	},
	{
		index: 3, visualType: 'pexels_stock', start: 9.2, end: 12.0,
		narration: 'And it still landed humans on the Moon.',
		onScreenText: 'Still landed on the MOON', emphasis: 'MOON', clip: null, stat: null,
	},
];

const words: Word[] = scenes.flatMap((s) => timed(s.narration, s.start + 0.1));

export const sampleProps: ShortProps = {
	title: 'Sample Short',
	hook: scenes[0].narration,
	durationInSeconds: 12,
	voice: null,
	music: null,
	musicDuckDb: -22,
	musicGapDb: -16,
	themeIndex: 0,
	words,
	scenes,
};
