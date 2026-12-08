import React from 'react';
import {Composition} from 'remotion';
import {sampleProps} from './sample-props';
import {ShortVideo} from './ShortVideo';

const FPS = 30;

// One composition. The Python pipeline passes real props with --props=build/props.json; the
// duration is derived from them, so every Short is exactly as long as its narration.
export const RemotionRoot: React.FC = () => (
	<Composition
		id="Short"
		component={ShortVideo}
		width={1080}
		height={1920}
		fps={FPS}
		durationInFrames={Math.ceil(sampleProps.durationInSeconds * FPS)}
		defaultProps={sampleProps}
		calculateMetadata={({props}) => ({
			durationInFrames: Math.max(FPS, Math.ceil(props.durationInSeconds * FPS)),
		})}
	/>
);
