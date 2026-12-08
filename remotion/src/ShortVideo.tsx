import React from 'react';
import {AbsoluteFill, Html5Audio, Sequence, staticFile, useVideoConfig} from 'remotion';
import {Captions} from './components/Captions';
import {MusicBed} from './components/MusicBed';
import {FlashCut, ProgressBar, SceneTransition} from './components/Overlays';
import {SceneVisual} from './components/Scenes';
import {getTheme} from './theme';
import type {ShortProps} from './types';

// Frames the outgoing scene stays mounted underneath the incoming one, so entrances
// transition over real content instead of a blank frame.
const OVERLAP = 8;

export const ShortVideo: React.FC<ShortProps> = ({scenes, words, voice, music, musicDuckDb, musicGapDb, themeIndex}) => {
	const {fps, durationInFrames} = useVideoConfig();
	const theme = getTheme(themeIndex);

	return (
		<AbsoluteFill style={{backgroundColor: theme.bgTop}}>
			{scenes.map((scene, i) => {
				const from = Math.round(scene.start * fps);
				const isLast = i === scenes.length - 1;
				const nextFrom = isLast ? durationInFrames : Math.round(scenes[i + 1].start * fps);
				const duration = Math.max(1, nextFrom - from + (isLast ? 0 : OVERLAP));
				return (
					<Sequence key={scene.index} from={from} durationInFrames={duration} premountFor={fps} name={`${i + 1}. ${scene.visualType}`}>
						<SceneTransition index={i}>
							<SceneVisual scene={scene} theme={theme} isHook={i === 0} />
						</SceneTransition>
					</Sequence>
				);
			})}

			{scenes.slice(1).map((scene) => (
				<Sequence key={`cut-${scene.index}`} from={Math.round(scene.start * fps)} durationInFrames={12} name="flash cut">
					<FlashCut theme={theme} />
				</Sequence>
			))}

			<Captions words={words} theme={theme} />
			<ProgressBar scenes={scenes} theme={theme} />

			{voice ? <Html5Audio src={staticFile(voice)} /> : null}
			{music ? <MusicBed src={music} words={words} duckDb={musicDuckDb} gapDb={musicGapDb} /> : null}
		</AbsoluteFill>
	);
};
