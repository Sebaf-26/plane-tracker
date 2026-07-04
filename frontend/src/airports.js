// Aeroporti/campi di volo della Toscana mostrati come riferimento sulla mappa.
// type: 'major' (aeroporti commerciali), 'minor' (aviazione generale), 'military' (basi militari)
export const AIRPORTS = [
  { icao: 'LIRP', iata: 'PSA', name: 'Pisa – Galileo Galilei', lat: 43.6838, lon: 10.3927, type: 'major' },
  { icao: 'LIRQ', iata: 'FLR', name: 'Firenze – Peretola (Vespucci)', lat: 43.8100, lon: 11.2050, type: 'major' },
  { icao: 'LILQ', iata: null, name: 'Massa-Cinquale (dei Marmi)', lat: 43.9856, lon: 10.1431, type: 'minor' },
  { icao: 'LIQL', iata: 'LCV', name: 'Lucca-Tassignano', lat: 43.8257, lon: 10.5786, type: 'minor' },
  { icao: 'LIQS', iata: 'SAY', name: 'Siena-Ampugnano', lat: 43.2563, lon: 11.2550, type: 'minor' },
  { icao: 'LIRS', iata: 'GRS', name: 'Grosseto (Base Aerea Militare)', lat: 42.7597, lon: 11.0719, type: 'military' },
]
