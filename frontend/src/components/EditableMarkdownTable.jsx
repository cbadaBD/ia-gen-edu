import { useState, useEffect } from 'react';
import { parseMarkdownTable, serializeMarkdownTable } from '../utils/markdownUtils';

export default function EditableMarkdownTable({ value, onChange, disabled }) {
  const [table, setTable] = useState(null);

  useEffect(() => {
    const parsed = parseMarkdownTable(value);
    if (parsed) setTable(parsed);
  }, [value]);

  if (!table) return null;

  const updateCell = (rowIndex, colIndex, newValue) => {
    const newRows = [...table.rows];
    newRows[rowIndex][colIndex] = newValue.replace(/\n|\|/g, ' '); // No newlines or pipes in markdown table cells
    setTable({ ...table, rows: newRows });
    onChange(serializeMarkdownTable(table.headers, newRows));
  };

  const updateHeader = (colIndex, newValue) => {
    const newHeaders = [...table.headers];
    newHeaders[colIndex] = newValue.replace(/\n|\|/g, ' ');
    setTable({ ...table, headers: newHeaders });
    onChange(serializeMarkdownTable(newHeaders, table.rows));
  };

  return (
    <div className="w-full overflow-x-auto rounded-xl border border-slate-700 mt-2">
      <table className="w-full text-sm text-left text-slate-300">
        <thead className="text-xs uppercase bg-slate-800 border-b border-slate-700">
          <tr>
            {table.headers.map((header, i) => (
              <th key={i} className="font-bold border-r border-slate-700 last:border-0">
                <textarea
                  value={header}
                  onChange={(e) => updateHeader(i, e.target.value)}
                  disabled={disabled}
                  className="w-full bg-transparent p-3 outline-none resize-none font-bold placeholder:text-slate-500"
                  rows={1}
                />
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {table.rows.map((row, rowIndex) => (
            <tr key={rowIndex} className="border-b border-slate-700/50 bg-slate-900/30 hover:bg-slate-800/30 transition-colors">
              {row.map((cell, colIndex) => (
                <td key={colIndex} className="p-0 border-r border-slate-700/50 last:border-0 align-top">
                  <textarea
                    value={cell}
                    onChange={(e) => updateCell(rowIndex, colIndex, e.target.value)}
                    disabled={disabled}
                    className="w-full h-full min-h-[60px] bg-transparent p-3 outline-none resize-y min-w-[150px] leading-relaxed"
                  />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
