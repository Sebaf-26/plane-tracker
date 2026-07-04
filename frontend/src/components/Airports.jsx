import { Marker, Popup } from 'react-leaflet'
import L from 'leaflet'

const COLORS = {
  major: '#0a84ff',
  minor: '#8e8e93',
  military: '#ff453a',
}

function makeIcon(type) {
  const color = COLORS[type] ?? COLORS.minor
  const size = type === 'major' ? 18 : 14
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="${size}" height="${size}">
    <circle cx="12" cy="12" r="9" fill="${color}" fill-opacity="0.22" stroke="${color}" stroke-width="2"/>
    <path d="M12 5v14M5 12h14" stroke="${color}" stroke-width="2" stroke-linecap="round"/>
  </svg>`
  const half = size / 2
  return L.divIcon({
    html: `<div style="filter:drop-shadow(0 1px 2px rgba(0,0,0,0.8))">${svg}</div>`,
    className: '',
    iconSize: [size, size],
    iconAnchor: [half, half],
    popupAnchor: [0, -half - 2],
  })
}

export default function Airports({ airports }) {
  return (
    <>
      {airports.map((a) => (
        <Marker
          key={a.icao}
          position={[a.lat, a.lon]}
          icon={makeIcon(a.type)}
          zIndexOffset={-800}
        >
          <Popup>
            <div style={{ padding: '4px 2px', minWidth: 160 }}>
              <div style={{ fontSize: 15, fontWeight: 700, marginBottom: 3 }}>{a.name}</div>
              <div style={{ fontSize: 12, color: '#888', fontFamily: 'monospace' }}>
                {a.icao}{a.iata ? ` / ${a.iata}` : ''}
              </div>
            </div>
          </Popup>
        </Marker>
      ))}
    </>
  )
}
