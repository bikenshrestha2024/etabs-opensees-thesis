// Render the static JSON snapshot. [REF docs/source/tools/audit_value_citations.py.md]
import fs from 'node:fs/promises';
import path from 'node:path';
import { Workbook, SpreadsheetFile } from '@oai/artifact-tool';

const folder = path.resolve(process.argv[2]);
const report = JSON.parse(await fs.readFile(path.join(folder, 'VALUE_CITATIONS.json'), 'utf8'));
const workbook = Workbook.create();
const navy = '#183248';
const accent = '#126762';
const sheets = [];
const fields = {
  Key: 365, Value: 186, Unit: 126, Source: 98, Source_title: 460, Source_authors: 390,
  DOI: 315, Cited_pages: 140, PDF_pages: 130, Table: 185, Figure: 186, Locator: 480,
  Rechecked_locator: 430, Unrecorded: 310, Source_URL: 420, Printed_value: 175,
  Printed_unit: 150, Value_basis: 275, Check: 230, Runtime_module_paths: 480,
  Consumer: 520, Recheck_note: 475, Rechecked_source_unit: 205, Meaning: 590,
};

function valueOf(record, key) {
  const value = record[key];
  if (value === undefined || value === '') return null;
  if (key === 'Value' || key === 'Printed_value') return Number(value);
  return typeof value === 'string' && value.startsWith('=') ? "'" + value : value;
}

function writeTable(name, records, columns, rowHeight) {
  const sheet = workbook.worksheets.add(name);
  sheets.push(sheet);
  sheet.showGridLines = false;
  const keys = Object.keys(columns);
  const labels = keys.map(k => k.replaceAll('_', ' '));
  const count = records.length;
  const area = sheet.getRangeByIndexes(0, 0, count + 1, keys.length);
  area.values = [labels, ...records.map(row => keys.map(key => valueOf(row, key)))];
  area.format.font = {name: 'Arial', size: 10, color: navy};
  area.format.verticalAlignment = 'center';
  area.format.wrapText = true;
  area.format.rowHeight = rowHeight;
  keys.forEach((key, i) => { sheet.getCell(0, i).format.columnWidthPx = columns[key]; });
  const table = sheet.tables.add(area, true, name + 'Index');
  table.style = 'TableStyleLight1';
  table.showFilterButton = true;
  const headers = sheet.getRangeByIndexes(0, 0, 1, keys.length);
  headers.format.fill = name === 'Values' ? navy : accent;
  headers.format.font = {name: 'Arial', size: 10, color: '#FFFFFF', bold: true};
  headers.format.horizontalAlignment = 'center';
  headers.format.rowHeight = 28;
  sheet.freezePanes.freezeRows(1);
  sheet.freezePanes.freezeColumns(1);
  return sheet;
}

const values = writeTable('Values', report.values, fields, 60);
values.tabColor = navy;
writeTable('Locations', report.locations, {File: 495, Location: 345, Kind: 220, Source: 98, Key: 390}, 42);
writeTable('Sources', report.sources, {Source: 98, Title: 490, Authors: 440, DOI: 320, URL: 390, Alias: 98}, 64);
writeTable('Files', report.files, {File: 590, Format: 105, Status: 260, Key_links: 135, Mentions: 130, SHA256: 545}, 42);
const notes = [
  ['Snapshot', report.head + ' • Tracked paths, working copies. Use Files to check content hashes.'],
  ['Find a value', 'Filter Locations by file and search Values for the key. For rows without a key, use the source ID in Sources.'],
  ['Check the source', 'Compare the number and unit with the printed fields. Use the full locator and recheck note to interpret table or figure labels, including comparisons.'],
  ['Page numbering', 'Cited pages use the publication pagination. PDF pages count from the start of the reviewed copy. Blank fields have no recorded label or may be inapplicable.'],
  ['Precision', 'Excel displays numeric values at spreadsheet precision. VALUE_CITATIONS.json retains the original decimal strings, qualifications and other register fields.'],
  ['Locations', 'Code lines start at 1. JSON uses escaped slash paths (JSON Pointer). Excel uses worksheet and cell addresses. Formulas contribute only quoted text.'],
  ['KEY_TEXT', 'An exact registered key occurs here, possibly in a test or a definition.'],
  ['TEST_OBSERVED', 'The runtime consumer index records a read in tests. It supplies a module path without a line number.'],
  ['CATALOG_COMPARISON', 'The material card is compared with this source. Check the consumer expression and any documented differences before drawing conclusions.'],
  ['ID, DOI, STANDARD_EDITION', 'Candidate text matches only. Similar identifiers, element tags and cell names may be unrelated.'],
  ['NO_EXPLICIT_LINK', 'Review for untagged inputs. The scan cannot establish a source from a number alone.'],
  ['Engineering acceptance', report.engineering_acceptance + ' • Check source applicability and model calibration separately.'],
];
writeTable('Guide', notes.map(([Topic, Explanation]) => ({Topic, Explanation})), {Topic: 285, Explanation: 795}, 44);

workbook.recalculate();
console.log((await workbook.inspect({kind: 'table', range: 'Values!A1:K3', tableMaxRows: 3,
  tableMaxCols: 11, maxChars: 1200, include: 'values,formulas'})).ndjson);
console.log((await workbook.inspect({kind: 'match', searchTerm: '#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',
  options: {useRegex: true, maxResults: 5}})).ndjson);
const previews = process.argv[3];
if (previews) {
  await fs.mkdir(previews, {recursive: true});
  for (const sheet of sheets) {
    const range = sheet.name === 'Values' ? 'A1:F5' : sheet.name === 'Guide' ? 'A1:B6' : 'A1:D5';
    const image = await workbook.render({sheetName: sheet.name, range, scale: 1, format: 'png'});
    await fs.writeFile(path.join(previews, sheet.name + '.png'), new Uint8Array(await image.arrayBuffer()));
  }
}
const output = await SpreadsheetFile.exportXlsx(workbook);
const staging = await fs.mkdtemp(path.join(folder, '.citations-'));
try {
  const scratch = path.join(staging, 'VALUE_CITATIONS.xlsx');
  await output.save(scratch);
  await fs.link(scratch, path.join(folder, 'VALUE_CITATIONS.xlsx'));
} finally {
  await fs.rm(staging, {recursive: true, force: true});
}
