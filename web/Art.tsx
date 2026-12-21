import { memo, useEffect, useRef } from 'react'

const { sin, cos, exp, PI, pow } = Math

function drawWave(canvas: HTMLCanvasElement) {
  const width = 1000,
    height = 280,
    scale = 2
  canvas.width = width * scale
  canvas.height = height * scale
  const g = canvas.getContext('2d')!
  g.scale(scale, scale)
  let seed = 429
  function random() {
    seed = (seed * 16807) % 2147483647
    return seed / 2147483647
  }
  function dot(x: number, y: number, r: number) {
    g.beginPath()
    g.arc(x, y, r, 0, 2 * PI)
    g.fill()
  }
  const hill = (x: number, c: number, r: number) => exp(-pow((x - c) / r, 2))
  function wave(x: number, z: number) {
    return (
      212 +
      102 * z -
      (95 + 56 * z) * hill(x, 293 + 164 * z, 141 + 74 * z) +
      (12 - 120 * z) * hill(x, 575 + 71 * z, 125) -
      (172 + 22 * sin(z * PI * 2)) * hill(x, 788 - 128 * z, 148 + 38 * z) -
      93 * hill(x, 1120 - 130 * z, 117) +
      37 * sin(z * 6.6 + x * 0.006)
    )
  }
  // A projected point lattice, folded into crests. The lit edges are finer than the foreground.
  for (let layer = 0; layer < 3; layer++) {
    const rows = [54, 110, 36][layer]
    for (let a = 0; a < rows; a++) {
      const z = a / rows
      const gap = layer === 0 ? 5 : layer === 1 ? 3.05 + 1.75 * z : 5.6
      let hue = 244 + 26 * z,
        opacity = 0.72
      if (layer === 0) {
        hue = 224 + 30 * z
        opacity = 0.29
      }
      if (layer === 2) {
        hue = 247 + 26 * z
        opacity = 0.46
      }
      g.fillStyle = 'hsla(' + hue + ',94%,' + (layer === 1 ? 50 + z * 10 : 67) + '%,' + opacity + ')'
      for (let b = -45; b < 360; b++) {
        const x = b * gap + 128 * z + 16 * sin(6 * z + b * 0.021)
        if (x > 1010 || x < 0) continue
        let y = wave(x, z)
        if (layer === 0) y = wave(x + 50, 0.85 - z * 0.56) - 36 - 56 * cos(z * 4 + x * 0.005)
        if (layer === 2)
          y =
            275 +
            98 * z -
            104 * hill(x, 560 + 400 * z, 202) -
            126 * hill(x, 1042 - 50 * z, 194) +
            33 * cos(z * 2 + x * 0.009)
        const size = (0.55 + z * 0.8) * (0.85 + 0.26 * cos(x * 0.018 + z * 4))
        if (y > -3 && y < 283) dot(x, y, layer === 1 ? size : 0.83)
      }
    }
  }
  for (let j = 0; j < 4800; j++) {
    const x = random() * width,
      z = random(),
      y = wave(x, z) + 55 * (random() + random() - 1) * 2
    g.fillStyle = random() > 0.6 ? '#fff9' : '#6d37ff55'
    dot(x, y, random() * 1.15)
  }
  for (const [x, y] of [
    [345, 73],
    [593, 86],
    [896, 194],
    [751, 100],
    [467, 210],
    [970, 35],
    [660, 251],
  ]) {
    const glow = g.createRadialGradient(x, y, 1, x, y, 17)
    glow.addColorStop(0, '#ffffff')
    glow.addColorStop(1, '#ffffff00')
    g.fillStyle = glow
    dot(x, y, 17)
    g.strokeStyle = '#ffffffdc'
    g.lineWidth = 0.8
    g.beginPath()
    g.moveTo(x - 9, y)
    g.lineTo(x + 9, y)
    g.moveTo(x, y - 9)
    g.lineTo(x, y + 9)
    g.stroke()
    g.fillStyle = 'white'
    dot(x, y, 2.4)
  }
}
export const Wave = memo(function Wave() {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    if (ref.current) drawWave(ref.current)
  }, [])
  return (
    <div className="wave" aria-hidden>
      <canvas ref={ref} />
    </div>
  )
})

const colors: Record<string, string[]> = {
  synth: ['#160c3e', '#6932ee', '#d69dff'],
  touch: ['#061831', '#0278bd', '#48eefe'],
  stitch: ['#082b2b', '#008a74', '#80ffde'],
  print: ['#351409', '#c05c12', '#ffe195'],
  parcel: ['#331236', '#d53881', '#ff98c8'],
  echo: ['#100c3c', '#4837ed', '#9be7ff'],
  motion: ['#210a35', '#9341d0', '#febfff'],
  motor: ['#321017', '#d02144', '#ffbbb6'],
  light: ['#14102d', '#3443cf', '#74e0ff'],
  custom: ['#0f182b', '#495ccc', '#dfe4ff'],
}
function drawTile(canvas: HTMLCanvasElement, code: string) {
  const [dark, mid, light] = colors[code] || colors.custom
  canvas.width = 360
  canvas.height = 246
  const g = canvas.getContext('2d')!
  g.scale(3, 3)
  const bg = g.createRadialGradient(64, 42, 2, 64, 42, 68)
  bg.addColorStop(0, mid)
  bg.addColorStop(1, dark)
  g.fillStyle = bg
  g.fillRect(0, 0, 120, 82)
  g.fillStyle = dark + '99'
  g.fillRect(0, 0, 120, 82)
  g.fillStyle = light + '66'
  for (let i = 0; i < 120; i += 5) for (let j = 1; j < 85; j += 5) g.fillRect(i, j, 0.8, 0.8)
  g.strokeStyle = light
  g.shadowColor = light
  g.shadowBlur = 8
  function line(points: number[][], w: number, alpha: number) {
    g.globalAlpha = alpha
    g.beginPath()
    points.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y)))
    g.lineWidth = w
    g.stroke()
  }
  if (['synth', 'motor', 'custom'].includes(code)) {
    for (let x = 0; x < 121; x += 1.9) {
      const h =
        1.7 +
        Math.abs(6 * sin(x * 1.1) + 4 * cos(x * 0.7) + 19 * sin(x * 0.092 - 0.4) * pow(cos(x * 0.17), 2)) *
          (0.97 + 0.2 * sin(x * 0.5))
      line(
        [
          [x, 41 - h],
          [x, 41 + h],
        ],
        1.25,
        1,
      )
    }
    g.strokeStyle = 'white'
    line(
      [
        [0, 41],
        [120, 41],
      ],
      0.75,
      1,
    )
  } else if (code === 'stitch') {
    for (let i = 0; i < 13; i++) {
      line(
        Array.from({ length: 350 }, (_, j) => {
          const a = (j * PI) / 174,
            r = 31 * cos(3 * a) + i * 0.53
          return [60 + 1.22 * r * sin(a + i * 0.045), 39 + r * cos(a + i * 0.045)]
        }),
        0.76,
        0.76,
      )
    }
  } else if (code === 'touch') {
    for (let j = 0; j < 8; j++)
      line(
        [
          [j * 22 - 28, 86],
          [j * 22 + 12, -6],
        ],
        0.8,
        0.48,
      )
    for (let j = 0; j < 7; j++)
      line(
        [
          [0, j * 17 - 4],
          [120, j * 17 - 16],
        ],
        0.8,
        0.48,
      )
    for (const [x, y] of [
      [43, 53],
      [84, 22],
    ]) {
      const glow = g.createRadialGradient(x, y, 1, x, y, 30)
      glow.addColorStop(0, '#fff')
      glow.addColorStop(0.32, light)
      glow.addColorStop(1, mid + '00')
      g.fillStyle = glow
      g.fillRect(x - 30, y - 30, 60, 60)
      for (let j = 1; j <= 3; j++) {
        g.globalAlpha = 0.95
        g.beginPath()
        g.ellipse(x, y, j * 8, j * 5, -0.23, 0, 2 * PI)
        g.lineWidth = 1.3
        g.stroke()
      }
    }
  } else if (code === 'parcel') {
    for (let y = 7; y < 39; y += 5)
      line(
        [
          [60, y],
          [96, y + 17],
          [60, y + 33],
          [24, y + 17],
          [60, y],
        ],
        1,
        0.88,
      )
    for (const [x, y] of [
      [60, 7],
      [96, 24],
      [60, 40],
      [24, 24],
    ])
      line(
        [
          [x, y],
          [x, y + 30],
        ],
        1,
        1,
      )
  } else if (code === 'print') {
    g.rotate(-0.25)
    for (let y = 5; y < 120; y += 4)
      line(
        [
          [-30, y],
          [130, y],
        ],
        y % 20 === 5 ? 3 : 1.5,
        y % 20 === 5 ? 1 : 0.35,
      )
    for (let x = 3; x < 90; x += 24)
      line(
        [
          [x, 34],
          [x, 103],
        ],
        2,
        0.73,
      )
  } else {
    for (let j = 0; j < 12; j++)
      line(
        Array.from({ length: 121 }, (_, x) => [x, 24 + j * 3 + 17 * sin(x * 0.072 + j * 0.25)]),
        1,
        0.85,
      )
  }
}
export const Tile = memo(function Tile({ code }: { code: string }) {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    if (ref.current) drawTile(ref.current, code)
  }, [code])
  return <canvas aria-hidden className="tile" ref={ref} />
})

export function Spark({ data, id }: { data: number[]; id: number }) {
  const values = data.length > 1 ? data : [0, data[0] || 0]
  const min = Math.min(...values),
    max = Math.max(...values)
  if (!data.length) return null
  if (id === 1 || id === 3) {
    const w = 107 / values.length
    return (
      <svg viewBox="0 0 108 46" className="spark" aria-hidden preserveAspectRatio="none">
        {values.map((v, i) => {
          const h = (37 * v) / (max || 1)
          return (
            <rect
              key={i}
              x={i * w}
              y={41 - h}
              rx={w * 0.21}
              width={w * 0.69}
              height={h}
              fill="currentColor"
              opacity={0.38 + 0.52 * (v / (max || 1))}
            />
          )
        })}
      </svg>
    )
  }
  const points = values.map((n, i) => [
    (i * 106) / (values.length - 1),
    36 - (30 * (n - min)) / (max - min || 1),
  ])
  const path = points
    .map(([x, y], i) => {
      if (!i) return 'M0 ' + y
      const [last, previous] = points[i - 1],
        a = (last + x) / 2
      return 'C' + a + ' ' + previous + ' ' + a + ' ' + y + ' ' + x + ' ' + y
    })
    .join(' ')
  return (
    <svg viewBox="0 0 108 46" className="spark" aria-hidden preserveAspectRatio="none">
      <defs>
        <linearGradient id={'s' + id} x1="0" y1="0" x2="0" y2="1">
          <stop stopColor="currentColor" stopOpacity=".22" />
          <stop offset="1" stopColor="currentColor" stopOpacity="0" />
        </linearGradient>
      </defs>
      <path d={path + 'L106 46H0Z'} fill={'url(#s' + id + ')'} />
      <path d={path} fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
    </svg>
  )
}
