import { strToU8, zipSync } from 'fflate'

export interface AnalysisExportMatch {
  kickoff: string
  league: string
  homeTeam: string
  awayTeam: string
  prediction: string
  homeWin?: number
  draw?: number
  awayWin?: number
  over25?: number
  btts?: number
  confidence?: number
  expectedGoals?: string
}

type CellValue = string | number | null

const HEADERS = [
  'Date / heure',
  'Compétition',
  'Rencontre',
  'Pronostic',
  'Domicile (1)',
  'Nul (N)',
  'Extérieur (2)',
  '+2,5 buts',
  'Les 2 marquent',
  'Confiance /10',
  'Buts attendus',
]

function escapeXml(value: string) {
  return value
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&apos;')
}

function columnName(index: number) {
  let name = ''
  let value = index + 1
  while (value > 0) {
    const remainder = (value - 1) % 26
    name = String.fromCharCode(65 + remainder) + name
    value = Math.floor((value - 1) / 26)
  }
  return name
}

function probability(value: number | undefined): number | null {
  if (value === undefined || !Number.isFinite(value)) return null
  const normalized = value <= 1 ? value : value / 100
  return normalized >= 0 && normalized <= 1 ? normalized : null
}

function numberCell(reference: string, value: number, style: number) {
  return `<c r="${reference}" s="${style}" t="n"><v>${value}</v></c>`
}

function textCell(reference: string, value: string, style = 0) {
  return `<c r="${reference}" s="${style}" t="inlineStr"><is><t xml:space="preserve">${escapeXml(value)}</t></is></c>`
}

function emptyCell(reference: string) {
  return `<c r="${reference}"/>`
}

function worksheetRow(rowNumber: number, cells: string[], height?: number) {
  const rowHeight = height ? ` ht="${height}" customHeight="1"` : ''
  return `<row r="${rowNumber}"${rowHeight}>${cells.join('')}</row>`
}

function buildWorksheet(
  matches: readonly AnalysisExportMatch[],
  periodLabel: string,
  generatedAt: Date,
  hasLogo: boolean,
) {
  const rows = [
    worksheetRow(1, [
      emptyCell('A1'),
      textCell('B1', 'Strick Analysis · Analyses de matchs', 1),
    ], 42),
    worksheetRow(2, [
      textCell('A2', 'Période', 2),
      textCell('B2', periodLabel),
    ]),
    worksheetRow(3, [
      textCell('A3', 'Exporté le', 2),
      textCell('B3', new Intl.DateTimeFormat('fr-FR', {
        dateStyle: 'medium',
        timeStyle: 'short',
      }).format(generatedAt)),
    ]),
    worksheetRow(4, HEADERS.map((header, index) =>
      textCell(`${columnName(index)}4`, header, 2),
    ), 32),
  ]

  matches.forEach((match, index) => {
    const rowNumber = index + 5
    const values: CellValue[] = [
      match.kickoff,
      match.league,
      `${match.homeTeam} – ${match.awayTeam}`,
      match.prediction,
      probability(match.homeWin),
      probability(match.draw),
      probability(match.awayWin),
      probability(match.over25),
      probability(match.btts),
      Number.isFinite(match.confidence) && (match.confidence ?? -1) >= 0
      && (match.confidence ?? 11) <= 10
        ? match.confidence ?? null
        : null,
      match.expectedGoals ?? null,
    ]
    const cells = values.map((value, columnIndex) => {
      const reference = `${columnName(columnIndex)}${rowNumber}`
      if (typeof value === 'number') {
        return numberCell(reference, value, columnIndex >= 4 && columnIndex <= 8 ? 3 : 4)
      }
      return value === null
        ? emptyCell(reference)
        : textCell(reference, value, columnIndex === 2 || columnIndex === 3 ? 5 : 0)
    })
    rows.push(worksheetRow(rowNumber, cells, 30))
  })

  const noteRow = matches.length + 5
  rows.push(worksheetRow(noteRow, [
    textCell(`A${noteRow}`, 'Probabilités indicatives, sans garantie de résultat.', 5),
  ]))

  const merges = [
    '<mergeCell ref="B1:K1"/>',
    '<mergeCell ref="B2:K2"/>',
    '<mergeCell ref="B3:K3"/>',
    `<mergeCell ref="A${noteRow}:K${noteRow}"/>`,
  ].join('')

  const drawing = hasLogo ? '<drawing r:id="rId1"/>' : ''
  const sheetRelationships = hasLogo
    ? `<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/drawing" Target="../drawings/drawing1.xml"/></Relationships>`
    : ''

  return {
    xml: `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheetViews><sheetView workbookViewId="0"><pane ySplit="4" topLeftCell="A5" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols><col min="1" max="1" width="21" customWidth="1"/><col min="2" max="2" width="27" customWidth="1"/><col min="3" max="3" width="38" customWidth="1"/><col min="4" max="4" width="32" customWidth="1"/><col min="5" max="9" width="15" customWidth="1"/><col min="10" max="10" width="16" customWidth="1"/><col min="11" max="11" width="20" customWidth="1"/></cols><sheetData>${rows.join('')}</sheetData><mergeCells count="4">${merges}</mergeCells><pageMargins left="0.25" right="0.25" top="0.5" bottom="0.5" header="0.2" footer="0.2"/><pageSetup orientation="landscape" paperSize="9"/>${drawing}</worksheet>`,
    relationships: sheetRelationships,
  }
}

function stylesXml() {
  return `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><numFmts count="2"><numFmt numFmtId="164" formatCode="0%"/><numFmt numFmtId="165" formatCode="0.0"/></numFmts><fonts count="3"><font><sz val="10"/><name val="Aptos"/></font><font><b/><sz val="16"/><color rgb="FF10221E"/><name val="Aptos Display"/></font><font><b/><color rgb="FFFFFFFF"/><name val="Aptos"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF176B58"/><bgColor indexed="64"/></patternFill></fill></fills><borders count="2"><border><left/><right/><top/><bottom/><diagonal/></border><border><left style="thin"><color rgb="FFE1E9E6"/></left><right style="thin"><color rgb="FFE1E9E6"/></right><top style="thin"><color rgb="FFE1E9E6"/></top><bottom style="thin"><color rgb="FFE1E9E6"/></bottom><diagonal/></border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="6"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"><alignment vertical="center"/></xf><xf numFmtId="0" fontId="2" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1"><alignment horizontal="center" vertical="center" wrapText="1"/></xf><xf numFmtId="164" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1"><alignment horizontal="center"/></xf><xf numFmtId="165" fontId="0" fillId="0" borderId="1" xfId="0" applyNumberFormat="1" applyBorder="1"><alignment horizontal="center"/></xf><xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1"><alignment vertical="center" wrapText="1"/></xf></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>`
}

function drawingXml() {
  return `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><xdr:wsDr xmlns:xdr="http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><xdr:oneCellAnchor><xdr:from><xdr:col>0</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>0</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:from><xdr:ext cx="1333500" cy="428625"/><xdr:pic><xdr:nvPicPr><xdr:cNvPr id="1" name="Strick Analysis logo"/><xdr:cNvPicPr><a:picLocks noChangeAspect="1"/></xdr:cNvPicPr></xdr:nvPicPr><xdr:blipFill><a:blip r:embed="rId1"/><a:stretch><a:fillRect/></a:stretch></xdr:blipFill><xdr:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="1333500" cy="428625"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></xdr:spPr></xdr:pic><xdr:clientData/></xdr:oneCellAnchor></xdr:wsDr>`
}

export function createAnalysisWorkbook(
  matches: readonly AnalysisExportMatch[],
  periodLabel: string,
  generatedAt = new Date(),
  logo?: Uint8Array,
) {
  if (matches.length === 0) throw new Error('Aucun match à exporter.')
  if (Number.isNaN(generatedAt.getTime())) throw new Error('Date d’export invalide.')

  const sheet = buildWorksheet(matches, periodLabel, generatedAt, Boolean(logo))
  const contentTypes = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>${logo ? '<Default Extension="png" ContentType="image/png"/><Override PartName="/xl/drawings/drawing1.xml" ContentType="application/vnd.openxmlformats-officedocument.drawing+xml"/>' : ''}<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>`
  const workbookRelationships =
    `<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>`
  const files: Record<string, Uint8Array> = {
    '[Content_Types].xml': strToU8(contentTypes),
    '_rels/.rels': strToU8(
      `<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>`,
    ),
    'xl/workbook.xml': strToU8(
      `<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Analyses" sheetId="1" r:id="rId1"/></sheets></workbook>`,
    ),
    'xl/_rels/workbook.xml.rels': strToU8(workbookRelationships),
    'xl/styles.xml': strToU8(stylesXml()),
    'xl/worksheets/sheet1.xml': strToU8(sheet.xml),
  }
  if (logo) {
    files['xl/worksheets/_rels/sheet1.xml.rels'] = strToU8(sheet.relationships)
    files['xl/drawings/drawing1.xml'] = strToU8(drawingXml())
    files['xl/drawings/_rels/drawing1.xml.rels'] = strToU8(
      `<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="../media/logo.png"/></Relationships>`,
    )
    files['xl/media/logo.png'] = logo
  }
  return zipSync(files)
}
