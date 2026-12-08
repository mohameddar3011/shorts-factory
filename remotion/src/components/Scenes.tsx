import React from 'react';
import {AbsoluteFill, OffthreadVideo, interpolate, staticFile, useCurrentFrame, useVideoConfig} from 'remotion';
import type {Theme} from '../theme';
import type {Scene} from '../types';
import {Background, GhostText, Vignette} from './Background';
import {KineticText} from './KineticText';
import {StatCallout} from './StatCallout';

/** `remotion_typography` scene: animated stage + kinetic headline + drifting ghost word. */
export const TypographyScene: React.FC<{scene: Scene; theme: Theme; isHook: boolean}> = ({scene, theme, isHook}) => {
	const frame = useCurrentFrame();
	const {durationInFrames} = useVideoConfig();
	const push = interpolate(frame, [0, durationInFrames], [1, 1.06]);
	const ghost = (scene.emphasis || scene.onScreenText.split(/\s+/)[0] || '').toUpperCase();
	return (
		<AbsoluteFill>
			<Background theme={theme} seed={scene.index * 1.3} />
			<GhostText text={ghost} top={isHook ? 1400 : 140} speed={isHook ? 3 : 2} />
			<Vignette />
			<AbsoluteFill style={{transform: `scale(${push})`}}>
				<KineticText
					text={scene.onScreenText}
					emphasis={scene.emphasis}
					theme={theme}
					variant={isHook ? 'hook' : 'normal'}
					top={isHook ? 380 : 440}
					warm={isHook}
				/>
			</AbsoluteFill>
		</AbsoluteFill>
	);
};

/** `pexels_stock` scene: footage with a slow Ken Burns move, colour grade and a kicker headline. */
export const StockScene: React.FC<{scene: Scene; theme: Theme}> = ({scene, theme}) => {
	const frame = useCurrentFrame();
	const {durationInFrames} = useVideoConfig();
	const p = frame / Math.max(1, durationInFrames);
	const dir = scene.index % 2 === 0 ? 1 : -1;
	const scale = interpolate(p, [0, 1], [1.04, 1.16]);
	const panX = interpolate(p, [0, 1], [-18 * dir, 18 * dir]);
	const panY = interpolate(p, [0, 1], [10, -14]);
	if (!scene.clip) return null;
	return (
		<AbsoluteFill style={{backgroundColor: theme.bgTop}}>
			<AbsoluteFill style={{transform: `scale(${scale}) translate(${panX}px, ${panY}px)`}}>
				<OffthreadVideo src={staticFile(scene.clip)} muted style={{width: '100%', height: '100%', objectFit: 'cover'}} />
			</AbsoluteFill>
			{/* colour grade: brand tint + darkened top/bottom so headline and captions stay legible */}
			<AbsoluteFill style={{background: theme.glowA, mixBlendMode: 'soft-light', opacity: 0.35}} />
			<AbsoluteFill
				style={{
					background:
						'linear-gradient(180deg, rgba(0,0,0,0.62) 0%, rgba(0,0,0,0.08) 28%, rgba(0,0,0,0.05) 52%, rgba(0,0,0,0.55) 72%, rgba(0,0,0,0.78) 100%)',
				}}
			/>
			<Vignette />
			<KineticText text={scene.onScreenText} emphasis={scene.emphasis} theme={theme} variant="kicker" top={230} delay={4} />
		</AbsoluteFill>
	);
};

export const SceneVisual: React.FC<{scene: Scene; theme: Theme; isHook: boolean}> = ({scene, theme, isHook}) => {
	if (scene.visualType === 'pexels_stock' && scene.clip) {
		return <StockScene scene={scene} theme={theme} />;
	}
	if (scene.visualType === 'remotion_chart' && scene.stat) {
		return (
			<AbsoluteFill>
				<StatCallout stat={scene.stat} headline={scene.onScreenText} emphasis={scene.emphasis} theme={theme} seed={scene.index * 1.3} />
			</AbsoluteFill>
		);
	}
	return <TypographyScene scene={scene} theme={theme} isHook={isHook} />;
};
