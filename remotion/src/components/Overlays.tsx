import React from 'react';
import {AbsoluteFill, interpolate, random, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import type {Theme} from '../theme';
import type {Scene} from '../types';

/** Segmented progress bar (one segment per beat) - a classic retention device. */
export const ProgressBar: React.FC<{scenes: Scene[]; theme: Theme}> = ({scenes, theme}) => {
	const frame = useCurrentFrame();
	const {fps} = useVideoConfig();
	const t = frame / fps;
	const total = scenes[scenes.length - 1]?.end || 1;
	const gap = 8;
	const width = 1080 - 48;
	return (
		<div style={{position: 'absolute', top: 26, left: 24, width, height: 12, display: 'flex', gap}}>
			{scenes.map((s) => {
				const w = ((s.end - s.start) / total) * (width - gap * (scenes.length - 1));
				const fill = Math.max(0, Math.min(1, (t - s.start) / Math.max(0.001, s.end - s.start)));
				return (
					<div key={s.index} style={{width: w, height: '100%', borderRadius: 6, background: 'rgba(255,255,255,0.22)', overflow: 'hidden'}}>
						<div style={{width: `${fill * 100}%`, height: '100%', background: theme.accent, boxShadow: `0 0 14px ${theme.accent}`}} />
					</div>
				);
			})}
		</div>
	);
};

export type TransitionStyle = 'zoom' | 'whip' | 'rise' | 'glitch';
const STYLES: TransitionStyle[] = ['zoom', 'whip', 'rise', 'glitch'];
export const transitionFor = (index: number): TransitionStyle => STYLES[(index - 1 + STYLES.length) % STYLES.length];

/**
 * Wraps a scene and animates its entrance. Scenes overlap the previous one by a few frames, so
 * the incoming scene (rendered on top) transitions over the outgoing one: zoom-blur punch-in,
 * whip pan, rise, or an RGB-split glitch. The hook (index 0) has no entrance: frame 0 must be
 * fully composed because it doubles as the feed thumbnail.
 */
export const SceneTransition: React.FC<{index: number; children: React.ReactNode}> = ({index, children}) => {
	const frame = useCurrentFrame();
	const {fps} = useVideoConfig();
	if (index === 0) return <AbsoluteFill>{children}</AbsoluteFill>;
	const style = transitionFor(index);
	const p = spring({frame, fps, config: {damping: 200, mass: 0.6}, durationInFrames: 11});
	const inv = 1 - p;
	let transform = 'none';
	let filter = 'none';
	let opacity = 1;
	if (style === 'zoom') {
		transform = `scale(${1 + 0.35 * inv})`;
		filter = `blur(${inv * 16}px)`;
		opacity = Math.min(1, p * 1.6);
	} else if (style === 'whip') {
		transform = `translateX(${inv * 1080}px) skewX(${-inv * 14}deg)`;
		filter = `blur(${inv * 12}px)`;
	} else if (style === 'rise') {
		transform = `translateY(${inv * 900}px) scale(${1 + 0.1 * inv})`;
		filter = `blur(${inv * 10}px)`;
	} else {
		const jitter = frame < 7 ? (random(`glitch-${index}-${frame}`) - 0.5) * 70 : 0;
		transform = `translateX(${jitter}px)`;
		filter = frame < 7 ? `drop-shadow(${12 * inv}px 0 0 rgba(255,0,80,0.8)) drop-shadow(${-12 * inv}px 0 0 rgba(0,240,255,0.8))` : 'none';
		opacity = frame < 2 ? 0.4 : 1;
	}
	return <AbsoluteFill style={{transform, filter, opacity}}>{children}</AbsoluteFill>;
};

/** Short white flash + accent light sweep laid over every cut. Mount in a <Sequence> at the cut. */
export const FlashCut: React.FC<{theme: Theme}> = ({theme}) => {
	const frame = useCurrentFrame();
	const flash = interpolate(frame, [0, 1, 6], [0, 0.42, 0], {extrapolateRight: 'clamp'});
	const sweep = interpolate(frame, [0, 10], [-40, 140], {extrapolateRight: 'clamp'});
	const sweepOpacity = interpolate(frame, [0, 3, 10], [0, 0.5, 0], {extrapolateRight: 'clamp'});
	return (
		<AbsoluteFill style={{pointerEvents: 'none'}}>
			<AbsoluteFill style={{background: '#FFFFFF', opacity: flash}} />
			<AbsoluteFill
				style={{
					opacity: sweepOpacity,
					background: `linear-gradient(115deg, transparent ${sweep - 25}%, ${theme.accent}AA ${sweep}%, transparent ${sweep + 25}%)`,
					mixBlendMode: 'screen',
				}}
			/>
		</AbsoluteFill>
	);
};
