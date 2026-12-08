import React from 'react';
import {spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {FONT_DISPLAY} from '../fonts';
import {normWord, type Theme} from '../theme';

type Variant = 'hook' | 'normal' | 'kicker';

const BASE_SIZE: Record<Variant, number> = {hook: 176, normal: 140, kicker: 84};
const STAGGER: Record<Variant, number> = {hook: 2, normal: 3, kicker: 2};

// Pick which word gets the highlight bar: exact match first, then a partial match.
const emphasisIndex = (words: string[], emphasis: string): number => {
	const target = normWord(emphasis);
	if (!target) return -1;
	const exact = words.findIndex((w) => normWord(w) === target);
	if (exact >= 0) return exact;
	return words.findIndex((w) => normWord(w).includes(target) || (normWord(w).length > 3 && target.includes(normWord(w))));
};

/**
 * Kinetic typography: every word springs in (rise + scale + slight rotation) with a stagger,
 * and the emphasis word gets an accent highlight bar that wipes in behind it.
 * `warm` pre-rolls the animation so the very first frame is already readable (the first frame
 * of a Short doubles as its thumbnail in the feed).
 */
export const KineticText: React.FC<{
	text: string;
	emphasis: string;
	theme: Theme;
	variant?: Variant;
	top: number;
	delay?: number;
	warm?: boolean;
	maxWidth?: number;
}> = ({text, emphasis, theme, variant = 'normal', top, delay = 0, warm = false, maxWidth = 940}) => {
	const frame = useCurrentFrame() - delay + (warm ? 26 : 0);
	const {fps} = useVideoConfig();
	const words = text.split(/\s+/).filter(Boolean);
	if (words.length === 0) return null;

	const emph = emphasisIndex(words, emphasis);
	const longest = Math.max(4, ...words.map((w) => w.length));
	// Anton is condensed: ~0.5em per uppercase glyph. Keep the longest word on one line.
	const fitLongest = Math.floor(maxWidth / (longest * 0.53));
	const fitCount = words.length > 6 ? BASE_SIZE[variant] * 0.72 : words.length > 4 ? BASE_SIZE[variant] * 0.86 : BASE_SIZE[variant];
	const fontSize = Math.min(BASE_SIZE[variant], fitLongest, fitCount);

	return (
		<div
			style={{
				position: 'absolute',
				top,
				left: (1080 - maxWidth) / 2,
				width: maxWidth,
				display: 'flex',
				flexWrap: 'wrap',
				justifyContent: 'center',
				alignContent: 'flex-start',
				columnGap: fontSize * 0.24,
				rowGap: fontSize * 0.04,
			}}
		>
			{words.map((word, i) => {
				const s = spring({frame: frame - i * STAGGER[variant], fps, config: {damping: 11, stiffness: 170, mass: 0.7}});
				const isEmph = i === emph;
				const sweep = isEmph
					? spring({frame: frame - i * STAGGER[variant] - 7, fps, config: {damping: 200}, durationInFrames: 10})
					: 0;
				const tilt = (i % 2 === 0 ? -1 : 1) * 9;
				return (
					<span
						key={`${word}-${i}`}
						style={{
							position: 'relative',
							display: 'inline-block',
							fontFamily: FONT_DISPLAY,
							fontSize,
							lineHeight: 1.04,
							letterSpacing: 1,
							textTransform: 'uppercase',
							padding: isEmph ? '0 0.14em' : 0,
							color: isEmph && sweep > 0.45 ? theme.bgTop : '#FFFFFF',
							opacity: Math.min(1, s * 1.5),
							transform: `translateY(${(1 - s) * 90}px) scale(${0.55 + 0.45 * s}) rotate(${(1 - s) * tilt}deg)`,
							textShadow: isEmph && sweep > 0.45 ? 'none' : '0 6px 28px rgba(0,0,0,0.55)',
						}}
					>
						{isEmph ? (
							<span
								style={{
									position: 'absolute',
									left: 0,
									right: 0,
									top: '0.06em',
									bottom: '0.02em',
									background: theme.accent,
									borderRadius: fontSize * 0.08,
									transform: `scaleX(${sweep}) skewX(-6deg)`,
									transformOrigin: 'left center',
									boxShadow: `0 0 ${fontSize * 0.4}px ${theme.accent}80`,
									zIndex: -1,
								}}
							/>
						) : null}
						{word}
					</span>
				);
			})}
		</div>
	);
};
