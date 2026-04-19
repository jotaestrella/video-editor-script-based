import {
  AbsoluteFill,
  interpolate,
  random,
  Sequence,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion'

type Props = {
  title: string
  subtitle: string
}

export const MyComp: React.FC<Props> = ({ title, subtitle }) => {
  return (
    <AbsoluteFill style={{ backgroundColor: '#0b1020' }}>
      <Background />
      <Particles count={60} />
      <Sequence from={10}>
        <Title text={title} />
      </Sequence>
      <Sequence from={45}>
        <Subtitle text={subtitle} />
      </Sequence>
      <Sequence from={90}>
        <ProgressBar />
      </Sequence>
    </AbsoluteFill>
  )
}

const Background: React.FC = () => {
  const frame = useCurrentFrame()
  const { durationInFrames } = useVideoConfig()
  const hueShift = interpolate(frame, [0, durationInFrames], [0, 40])
  return (
    <AbsoluteFill
      style={{
        background: `radial-gradient(circle at 50% 50%, hsl(${
          220 + hueShift
        }, 70%, 22%) 0%, #0b1020 70%)`,
      }}
    />
  )
}

const Particles: React.FC<{ count: number }> = ({ count }) => {
  const frame = useCurrentFrame()
  const { width, height } = useVideoConfig()
  return (
    <AbsoluteFill>
      {new Array(count).fill(0).map((_, i) => {
        const seed = `particle-${i}`
        const baseX = random(seed + 'x') * width
        const baseY = random(seed + 'y') * height
        const speed = 0.3 + random(seed + 's') * 1.2
        const size = 2 + random(seed + 'r') * 6
        const drift = Math.sin((frame + i * 4) / 30) * 25
        const y = (baseY - frame * speed + height) % height
        const opacity = 0.2 + random(seed + 'o') * 0.6
        return (
          <div
            key={i}
            style={{
              position: 'absolute',
              left: baseX + drift,
              top: y,
              width: size,
              height: size,
              borderRadius: '50%',
              backgroundColor: 'white',
              opacity,
              filter: 'blur(0.5px)',
            }}
          />
        )
      })}
    </AbsoluteFill>
  )
}

const Title: React.FC<{ text: string }> = ({ text }) => {
  const frame = useCurrentFrame()
  const { fps } = useVideoConfig()
  const enter = spring({ fps, frame, config: { damping: 14, mass: 0.8 } })
  const translateY = interpolate(enter, [0, 1], [60, 0])
  const opacity = interpolate(enter, [0, 1], [0, 1])
  return (
    <AbsoluteFill style={{ justifyContent: 'center', alignItems: 'center' }}>
      <h1
        style={{
          margin: 0,
          fontFamily: 'system-ui, -apple-system, Segoe UI, sans-serif',
          fontSize: 160,
          fontWeight: 800,
          color: 'white',
          letterSpacing: -3,
          transform: `translateY(${translateY}px)`,
          opacity,
          textShadow: '0 10px 40px rgba(0, 0, 0, 0.5)',
        }}
      >
        {text}
      </h1>
    </AbsoluteFill>
  )
}

const Subtitle: React.FC<{ text: string }> = ({ text }) => {
  const frame = useCurrentFrame()
  const opacity = interpolate(frame, [0, 20], [0, 1], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  })
  return (
    <AbsoluteFill
      style={{
        justifyContent: 'center',
        alignItems: 'center',
        paddingTop: 240,
      }}
    >
      <p
        style={{
          margin: 0,
          fontFamily: 'system-ui, -apple-system, Segoe UI, sans-serif',
          fontSize: 44,
          color: '#9fb1d8',
          opacity,
          letterSpacing: 1,
        }}
      >
        {text}
      </p>
    </AbsoluteFill>
  )
}

const ProgressBar: React.FC = () => {
  const frame = useCurrentFrame()
  const width = interpolate(frame, [0, 80], [0, 800], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  })
  return (
    <AbsoluteFill
      style={{
        justifyContent: 'flex-end',
        alignItems: 'center',
        paddingBottom: 120,
      }}
    >
      <div
        style={{
          width: 800,
          height: 6,
          borderRadius: 3,
          backgroundColor: 'rgba(255, 255, 255, 0.12)',
          overflow: 'hidden',
        }}
      >
        <div
          style={{
            width,
            height: '100%',
            background: 'linear-gradient(90deg, #6ea8fe, #c084fc)',
          }}
        />
      </div>
    </AbsoluteFill>
  )
}
