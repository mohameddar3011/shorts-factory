// Input props for the `Short` composition. Written by scripts/render_video.py into
// build/props.json. Times are in seconds on the narration timeline.

export type Word = {text: string; start: number; end: number};

export type Bar = {label: string; value: number};

export type Stat = {
	value: number;
	prefix: string;
	suffix: string;
	label: string;
	decimals: number;
	bars: Bar[];
};

export type VisualType = 'remotion_chart' | 'remotion_typography' | 'pexels_stock';

export type Scene = {
	index: number;
	visualType: VisualType;
	start: number;
	end: number;
	narration: string;
	onScreenText: string;
	emphasis: string;
	/** Path inside the public dir (build/), e.g. "clips/scene_2.mp4". */
	clip: string | null;
	stat: Stat | null;
};

export type ShortProps = {
	title: string;
	hook: string;
	durationInSeconds: number;
	/** Path inside the public dir, e.g. "voice.mp3". null = silent (studio previews). */
	voice: string | null;
	music: string | null;
	/** Music level while the narrator speaks (dB). */
	musicDuckDb: number;
	/** Music level in pauses longer than ~0.4 s (dB). */
	musicGapDb: number;
	themeIndex: number;
	words: Word[];
	scenes: Scene[];
};
