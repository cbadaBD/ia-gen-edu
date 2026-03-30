import { useState, useEffect } from 'react';
import { parseMarkdownTable, serializeMarkdownTable } from '../utils/markdownUtils';

// This matches the format: | Sesión | Título | Criterios de Evaluación | Principales Actividades |
export default function EditableSesionesGrid({ value, onChange, disabled }) {
  const [table, setTable] = useState(null);

  useEffect(() => {
    const parsed = parseMarkdownTable(value);
    if (parsed) setTable(parsed);
  }, [value]);

  if (!table) return null;

  const updateCell = (rowIndex, colIndex, newValue) => {
    const newRows = [...table.rows];
    newRows[rowIndex][colIndex] = newValue.replace(/\n|\|/g, ' ');
    setTable({ ...table, rows: newRows });
    onChange(serializeMarkdownTable(table.headers, newRows));
  };

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mt-2">
      {table.rows.map((row, rowIndex) => (
        <div key={rowIndex} className="bg-slate-900/40 border border-slate-700/80 rounded-xl overflow-hidden flex flex-col hover:border-slate-600 transition-colors shadow-lg">
          <div className="bg-slate-800/80 p-3 border-b border-slate-700 font-bold text-white flex justify-between items-center text-sm">
            <span>Sesión N° {rowIndex + 1}:</span>
            <span className="text-slate-400 font-medium">(4 horas)</span>
          </div>
          <div className="flex-1 flex flex-col text-sm">
            <div className="flex border-b border-slate-700/50">
              <div className="p-3 w-32 shrink-0 font-bold text-slate-400 border-r border-slate-700/50 bg-slate-800/20">
                Título:
              </div>
              <div className="p-0 flex-1">
                <textarea
                  value={row[1] || ''}
                  onChange={(e) => updateCell(rowIndex, 1, e.target.value)}
                  disabled={disabled}
                  className="w-full h-full bg-transparent p-3 outline-none resize-y min-h-[44px] text-slate-200"
                />
              </div>
            </div>
            
            <div className="flex border-b border-slate-700/50">
              <div className="p-3 w-32 shrink-0 font-bold text-slate-400 border-r border-slate-700/50 bg-slate-800/20">
                Criterio de evaluación:
              </div>
              <div className="p-0 flex-1">
                <textarea
                  value={row[2] || ''}
                  onChange={(e) => updateCell(rowIndex, 2, e.target.value)}
                  disabled={disabled}
                  className="w-full h-full bg-transparent p-3 outline-none resize-y min-h-[60px] text-slate-200"
                />
              </div>
            </div>

            <div className="flex flex-1">
              <div className="p-3 w-32 shrink-0 font-bold text-slate-400 border-r border-slate-700/50 bg-slate-800/20">
                Principales actividades de aprendizaje:
              </div>
              <div className="p-0 flex-1">
                <textarea
                  value={row[3] || ''}
                  onChange={(e) => updateCell(rowIndex, 3, e.target.value)}
                  disabled={disabled}
                  className="w-full h-full bg-transparent p-3 outline-none resize-y min-h-[80px] text-slate-200"
                />
              </div>
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
