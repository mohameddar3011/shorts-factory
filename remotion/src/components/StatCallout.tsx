import React from 'react';
import {interpolate, spring, useCurrentFrame, useVideoConfig} from 'remotion';
import {FONT_DISPLAY, FONT_UI} from '../fonts';
import {EASE, type Theme} from '../theme';
import type {Stat} from '../types';
import {Background, Vignette} from './Background';
import {KineticText} from './KineticText';

const formatNumber = (value: number, decimals: number) =>
	value.toLocaleString('en-US', {minimumFractionDigits: decimals, maximumFractionDigits: decimals});

const COUNT_START = 6;
const COUNT_FRAMES = 38;

// Big counting number. Eases out so the last digits settle slowly, then gives a small "land" bump.
// `maxWidth` keeps it inside the ring; a long unit ("km/h", "years") drops to a second line.
const HeroNumber: React.FC<{stat: Stat; theme: Theme; centerY: number; maxWidth: number; allowStack: boolean}> = ({
	stat,
	theme,
	centerY,
	maxWidth,
	allowStack,
}) => {
	const frame = useCurrentFrame();
	const {fps} = useVideoConfig();
	const progress = interpolate(frame, [COUNT_START, COUNT_START + COUNT_FRAMES], [0, 1], {
		extrapolateLeft: 'clamp',
		extrapolateRight: 'clamp',
		easing: EASE.snap,
	});
	const finalNumber = `${stat.prefix}${formatNumber(stat.value, stat.decimals)}`;
	const suffix = stat.suffix.trim();
	const inlineSuffix = !allowStack || suffix.length <= 2; // "%", "x", "km" stay on the number's line
	const glyphs = finalNumber.length + (inlineSuffix ? suffix.length * 0.8 : 0);
	const size = Math.min(270, Math.floor(maxWidth / (Math.max(glyphs, 2) * 0.5)));
	const land = spring({frame: frame - COUNT_START - COUNT_FRAMES + 4, fps, config: {damping: 9, stiffness: 220, mass: 0.6}});
	const enter = spring({frame, fps, config: {damping: 14, stiffness: 160}});
	const bump = 1 + 0.08 * Math.sin(Math.min(1, land) * Math.PI);
	const glow = `0 0 50px ${theme.accent}66, 0 10px 40px rgba(0,0,0,0.6)`;

	return (
		<div
			style={{
				position: 'absolute',
				left: 0,
				right: 0,
				top: centerY,
				transform: `translateY(-50%) scale(${(0.7 + 0.3 * enter) * bump})`,
				textAlign: 'center',
				fontFamily: FONT_DISPLAY,
				lineHeight: 1,
				color: theme.accent,
				fontVariantNumeric: 'tabular-nums',
				textShadow: glow,
				opacity: Math.min(1, enter * 1.4),
			}}
		>
			<div style={{fontSize: size}}>
				{stat.prefix}
				{formatNumber(stat.value * progress, stat.decimals)}
				{inlineSuffix && suffix ? <span style={{fontSize: size * 0.8, marginLeft: suffix === '%' ? 0 : size * 0.06}}>{suffix}</span> : null}
			</div>
			{!inlineSuffix ? (
				<div style={{fontSize: Math.min(110, size * 0.5), color: theme.accent2, marginTop: size * 0.04}}>{suffix}</div>
			) : null}
		</div>
	);
};

const Label: React.FC<{text: string; top: number; delay: number}> = ({text, top, delay}) => {
	const frame = useCurrentFrame();
	const p = interpolate(frame, [delay, delay + 12], [0, 1], {extrapolateLeft: 'clamp', extrapolateRight: 'clamp', easing: EASE.out});
	if (!text) return null;
	return (
		<div
			style={{
				position: 'absolute',
				top,
				left: 80,
				right: 80,
				textAlign: 'center',
				fontFamily: FONT_UI,
				fontWeight: 700,
				fontSize: 46,
				letterSpacing: 5,
				textTransform: 'uppercase',
				color: 'rgba(255,255,255,0.88)',
				opacity: p,
				transform: `translateY(${(1 - p) * 20}px)`,
				textShadow: '0 4px 18px rgba(0,0,0,0.6)',
			}}
		>
			{text}
		</div>
	);
};

// Progress ring around the hero number: shows the percentage for % stats, otherwise a
// decorative 3/4 sweep with a rotating dashed outer track.
const Ring: React.FC<{stat: Stat; theme: Theme; cx: number; cy: number}> = ({stat, theme, cx, cy}) => {
	const frame = useCurrentFrame();
	const isPercent = stat.suffix.includes('%') && stat.value > 0 && stat.value <= 100;
	const target = isPercent ? stat.value / 100 : 0.78;
	const p = interpolate(frame, [COUNT_START, COUNT_START + COUNT_FRAMES], [0, target], {
		extrapolateLeft: 'clamp',
		extrapolateRight: 'clamp',
		easing: EASE.snap,
	});
	const R = 300;
	const C = 2 * Math.PI * R;
	return (
		<svg width={1080} height={1920} style={{position: 'absolute', left: 0, top: 0}}>
			<defs>
				<linearGradient id="ringGrad" x1="0" y1="0" x2="1" y2="1">
					<stop offset="0%" stopColor={theme.accent} />
					<stop offset="100%" stopColor={theme.accent2} />
				</linearGradient>
			</defs>
			<circle cx={cx} cy={cy} r={R + 46} fill="none" stroke="rgba(255,255,255,0.14)" strokeWidth={4}
				strokeDasharray="4 22" transform={`rotate(${frame * 0.6} ${cx} ${cy})`} />
			<circle cx={cx} cy={cy} r={R} fill="none" stroke="rgba(255,255,255,0.10)" strokeWidth={26} />
			<circle cx={cx} cy={cy} r={R} fill="none" stroke="url(#ringGrad)" strokeWidth={26} strokeLinecap="round"
				strokeDasharray={C} strokeDashoffset={C * (1 - p)} transform={`rotate(-90 ${cx} ${cy})`}
				style={{filter: `drop-shadow(0 0 18px ${theme.accent}88)`}} />
		</svg>
	);
};

// Horizontal comparison bars; the largest value is highlighted in the accent colour.
const Bars: React.FC<{stat: Stat; theme: Theme; top: number}> = ({stat, theme, top}) => {
	const frame = useCurrentFrame();
	const {fps} = useVideoConfig();
	const bars = stat.bars.slice(0, 4);
	const max = Math.max(...bars.map((b) => Math.abs(b.value)), 1e-9);
	const maxIndex = bars.findIndex((b) => Math.abs(b.value) === max);
	const trackW = 920;
	return (
		<div style={{position: 'absolute', top, left: 80, width: trackW}}>
			{bars.map((bar, i) => {
				const grow = spring({frame: frame - 16 - i * 7, fps, config: {damping: 200}, durationInFrames: 26});
				const isMax = i === maxIndex;
				const width = Math.max(18, (Math.abs(bar.value) / max) * trackW * grow);
				return (
					<div key={`${bar.label}-${i}`} style={{marginBottom: 22, opacity: Math.min(1, grow * 3)}}>
						<div style={{display: 'flex', justifyContent: 'space-between', fontFamily: FONT_UI, fontWeight: 700, fontSize: 34, color: isMax ? theme.accent : 'rgba(255,255,255,0.85)', marginBottom: 8, textShadow: '0 3px 12px rgba(0,0,0,0.6)'}}>
							<span>{bar.label}</span>
							<span style={{fontVariantNumeric: 'tabular-nums'}}>
								{stat.prefix}
								{formatNumber(bar.value * grow, stat.decimals)}
								{stat.suffix}
							</span>
						</div>
						<div style={{height: 34, borderRadius: 17, background: 'rgba(255,255,255,0.10)', overflow: 'hidden'}}>
							<div
								style={{
									width,
									height: '100%',
									borderRadius: 17,
									background: isMax ? `linear-gradient(90deg, ${theme.accent2}, ${theme.accent})` : 'rgba(255,255,255,0.42)',
									boxShadow: isMax ? `0 0 24px ${theme.accent}88` : 'none',
								}}
							/>
						</div>
					</div>
				);
			})}
		</div>
	);
};

/** `remotion_chart` scene: kicker headline, counting hero number, label, ring or bar chart. */
export const StatCallout: React.FC<{stat: Stat; headline: string; emphasis: string; theme: Theme; seed: number}> = ({
	stat,
	headline,
	emphasis,
	theme,
	seed,
}) => {
	const hasBars = stat.bars.length >= 2;
	return (
		<>
			<Background theme={theme} seed={seed} />
			<Vignette />
			{hasBars ? null : <Ring stat={stat} theme={theme} cx={540} cy={690} />}
			<KineticText text={headline} emphasis={emphasis} theme={theme} variant="kicker" top={hasBars ? 230 : 200} />
			<HeroNumber stat={stat} theme={theme} centerY={hasBars ? 520 : 690} maxWidth={hasBars ? 900 : 500} allowStack={!hasBars} />
			<Label text={stat.label} top={hasBars ? 680 : 1035} delay={COUNT_START + 10} />
			{hasBars ? <Bars stat={stat} theme={theme} top={790} /> : null}
		</>
	);
};
