import React, {useMemo} from 'react';
import {Html5Audio, staticFile, useVideoConfig} from 'remotion';
import type {Word} from '../types';

const dbToGain = (db: number) => Math.pow(10, db / 20);

/**
 * Background music, ducked under the narration. While the narrator is speaking the bed sits at
 * `duckDb` (default -22 dB); in pauses longer than ~0.4 s it breathes up to `gapDb`. The gain
 * curve is precomputed per frame from the word timestamps and smoothed (fast attack, slow
 * release) so it never pumps. Also fades in at the start and out at the end.
 */
export const MusicBed: React.FC<{src: string; words: Word[]; duckDb: number; gapDb: number}> = ({src, words, duckDb, gapDb}) => {
	const {fps, durationInFrames} = useVideoConfig();

	const gains = useMemo(() => {
		const speaking = new Array<boolean>(durationInFrames).fill(false);
		for (const w of words) {
			const from = Math.max(0, Math.floor((w.start - 0.15) * fps));
			const to = Math.min(durationInFrames - 1, Math.ceil((w.end + 0.25) * fps));
			for (let f = from; f <= to; f++) speaking[f] = true;
		}
		const out: number[] = [];
		let level = duckDb;
		const fadeIn = Math.round(0.6 * fps);
		const fadeOut = Math.round(1.5 * fps);
		for (let f = 0; f < durationInFrames; f++) {
			const target = speaking[f] ? duckDb : gapDb;
			level += (target - level) * (target < level ? 0.35 : 0.07); // attack fast, release slow
			let gain = dbToGain(level);
			if (f < fadeIn) gain *= f / fadeIn;
			if (f > durationInFrames - fadeOut) gain *= Math.max(0, (durationInFrames - f) / fadeOut);
			out.push(gain);
		}
		return out;
	}, [words, fps, durationInFrames, duckDb, gapDb]);

	return (
		<Html5Audio
			src={staticFile(src)}
			loop
			loopVolumeCurveBehavior="extend"
			volume={(f) => gains[Math.max(0, Math.min(gains.length - 1, f))] ?? 0}
		/>
	);
};
