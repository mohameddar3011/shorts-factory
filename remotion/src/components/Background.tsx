import React from 'react';
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from 'remotion';
import {FONT_DISPLAY} from '../fonts';
import type {Theme} from '../theme';

// Animated motion-graphics stage: drifting colour glows over a dark gradient plus a slowly
// scrolling grid. Pure CSS gradients (no blur filters) so it renders fast.
export const Background: React.FC<{theme: Theme; seed?: number}> = ({theme, seed = 0}) => {
	const frame = useCurrentFrame();
	const {fps} = useVideoConfig();
	const t = frame / fps;
	const ax = 28 + 18 * Math.sin(t * 0.55 + seed);
	const ay = 26 + 12 * Math.cos(t * 0.45 + seed * 1.7);
	const bx = 72 + 18 * Math.cos(t * 0.4 + seed * 2.3);
	const by = 72 + 12 * Math.sin(t * 0.5 + seed);

	return (
		<AbsoluteFill>
			<AbsoluteFill
				style={{
					background: [
						`radial-gradient(circle at ${ax}% ${ay}%, ${theme.glowA}B3 0%, transparent 42%)`,
						`radial-gradient(circle at ${bx}% ${by}%, ${theme.glowB}73 0%, transparent 48%)`,
						`linear-gradient(180deg, ${theme.bgTop} 0%, ${theme.bgBottom} 100%)`,
					].join(', '),
				}}
			/>
			<AbsoluteFill
				style={{
					backgroundImage:
						'linear-gradient(rgba(255,255,255,0.055) 2px, transparent 2px), linear-gradient(90deg, rgba(255,255,255,0.055) 2px, transparent 2px)',
					backgroundSize: '108px 108px',
					backgroundPosition: `${(seed * 37) % 108}px ${(frame * 1.4) % 108}px`,
					maskImage: 'radial-gradient(ellipse 75% 60% at 50% 45%, black 20%, transparent 80%)',
					WebkitMaskImage: 'radial-gradient(ellipse 75% 60% at 50% 45%, black 20%, transparent 80%)',
				}}
			/>
		</AbsoluteFill>
	);
};

// Huge outlined word drifting behind the content - adds depth to text-only scenes.
export const GhostText: React.FC<{text: string; top: number; speed?: number}> = ({text, top, speed = 2.2}) => {
	const frame = useCurrentFrame();
	if (!text) return null;
	return (
		<div
			style={{
				position: 'absolute',
				top,
				left: 0,
				whiteSpace: 'nowrap',
				fontFamily: FONT_DISPLAY,
				fontSize: 420,
				lineHeight: 1,
				textTransform: 'uppercase',
				color: 'transparent',
				WebkitTextStroke: '3px rgba(255,255,255,0.08)',
				transform: `translateX(${80 - frame * speed}px)`,
			}}
		>
			{`${text} ${text} ${text}`}
		</div>
	);
};

export const Vignette: React.FC = () => (
	<AbsoluteFill
		style={{
			pointerEvents: 'none',
			background: 'radial-gradient(ellipse 110% 85% at 50% 48%, transparent 55%, rgba(0,0,0,0.55) 100%)',
		}}
	/>
);
