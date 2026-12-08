import React, {useMemo} from 'react';
import {spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {FONT_CAPTION} from '../fonts';
import {LAYOUT, type Theme} from '../theme';
import type {Word} from '../types';

type Group = {words: Word[]; start: number; end: number};

const MAX_WORDS = 3;
const MAX_CHARS = 16;
const PAUSE_BREAK = 0.3; // a pause this long starts a new caption group

// Group words into 1-3 word captions, breaking on natural pauses (TTS pauses at punctuation).
export const buildGroups = (words: Word[]): Group[] => {
	const groups: Group[] = [];
	let current: Word[] = [];
	for (const w of words) {
		if (current.length > 0) {
			const gap = w.start - current[current.length - 1].end;
			const chars = current.reduce((n, x) => n + x.text.length + 1, 0) + w.text.length;
			if (current.length >= MAX_WORDS || gap > PAUSE_BREAK || chars > MAX_CHARS) {
				groups.push({words: current, start: current[0].start, end: 0});
				current = [];
			}
		}
		current.push(w);
	}
	if (current.length > 0) groups.push({words: current, start: current[0].start, end: 0});
	groups.forEach((g, i) => {
		const lastEnd = g.words[g.words.length - 1].end;
		const next = groups[i + 1];
		// Hold until the next group starts, but clear the screen during long pauses.
		g.end = next ? (next.start - lastEnd > 0.6 ? lastEnd + 0.35 : next.start) : lastEnd + 0.5;
	});
	return groups;
};

/**
 * Hormozi-style retention captions: 1-3 huge uppercase words with a thick outline, the word
 * being spoken right now pops and turns the accent colour. Timings come straight from the
 * edge-tts WordBoundary events, so they are frame-accurate to the narration.
 */
export const Captions: React.FC<{words: Word[]; theme: Theme}> = ({words, theme}) => {
	const frame = useCurrentFrame();
	const {fps} = useVideoConfig();
	const t = frame / fps;
	const groups = useMemo(() => buildGroups(words), [words]);
	const group = groups.find((g) => t >= g.start && t < g.end);
	if (!group) return null;

	const groupFrame = frame - Math.round(group.start * fps);
	const pop = spring({frame: groupFrame, fps, config: {damping: 13, stiffness: 280, mass: 0.55}});
	const longest = Math.max(...group.words.map((w) => w.text.length));
	const fontSize = Math.min(100, Math.floor(940 / (Math.max(longest, 5) * 0.78)));

	return (
		<div
			style={{
				position: 'absolute',
				left: 50,
				right: 50,
				top: LAYOUT.captionCenterY,
				display: 'flex',
				justifyContent: 'center',
				transform: `translateY(-50%) scale(${0.72 + 0.28 * pop})`,
			}}
		>
			<div style={{display: 'flex', flexWrap: 'wrap', justifyContent: 'center', columnGap: fontSize * 0.5, rowGap: fontSize * 0.04, maxWidth: 960}}>
				{group.words.map((w, i) => {
					const next = group.words[i + 1];
					const active = t >= w.start && (next ? t < next.start : true);
					const wordPop = active
						? spring({frame: frame - Math.round(w.start * fps), fps, config: {damping: 9, stiffness: 320, mass: 0.5}})
						: 0;
					return (
						<span
							key={`${w.text}-${w.start}`}
							style={{
								display: 'inline-block',
								fontFamily: FONT_CAPTION,
								fontWeight: 900,
								fontSize,
								lineHeight: 1.08,
								letterSpacing: -1,
								textTransform: 'uppercase',
								color: active ? theme.accent : '#FFFFFF',
								WebkitTextStroke: `${Math.round(fontSize * 0.17)}px #000`,
								paintOrder: 'stroke fill',
								textShadow: '0 10px 28px rgba(0,0,0,0.55)',
								transform: `translateY(${-8 * wordPop}px) scale(${1 + 0.07 * wordPop}) rotate(${-2 * wordPop}deg)`,
								transformOrigin: 'center bottom',
							}}
						>
							{w.text}
						</span>
					);
				})}
			</div>
		</div>
	);
};
