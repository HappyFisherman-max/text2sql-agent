import { useEffect, useRef, useState } from 'react'
import * as echarts from 'echarts'

// 根据图表类型 + 结果数据生成 ECharts 配置
function buildOption(type, columns, rows) {
  if (!columns || !rows || rows.length === 0) return {}
  const labels = rows.map((r) => String(r[0]))
  const values = rows.map((r) => Number(r[1]))

  if (type === 'pie') {
    return {
      tooltip: { trigger: 'item' },
      series: [{
        type: 'pie',
        radius: '60%',
        data: labels.map((l, i) => ({ name: l, value: values[i] })),
      }],
    }
  }
  return {
    tooltip: { trigger: 'axis' },
    xAxis: { type: 'category', data: labels },
    yAxis: { type: 'value' },
    series: [{ type: type === 'table' ? 'bar' : type, data: values }],
  }
}

export default function App() {
  const [question, setQuestion] = useState('')
  const [schema, setSchema] = useState([])
  const [sql, setSql] = useState('')
  const [result, setResult] = useState(null) // {columns, rows}
  const [answer, setAnswer] = useState('')
  const [chartType, setChartType] = useState('table')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const chartRef = useRef(null)

  async function ask() {
    setLoading(true)
    setError('')
    setSql('')
    setResult(null)
    setAnswer('')
    setSchema([])

    try {
      const resp = await fetch('/chat/stream', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: question }),
      })
      const reader = resp.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop()
        for (const line of lines) {
          if (line.startsWith('data: ')) {
            handleEvent(JSON.parse(line.slice(6)))
          }
        }
      }
    } catch (e) {
      setError(String(e))
    } finally {
      setLoading(false)
    }
  }

  function handleEvent(event) {
    switch (event.type) {
      case 'schema':
        setSchema(event.tables)
        break
      case 'sql':
        setSql(event.sql)
        break
      case 'result':
        setResult({ columns: event.columns, rows: event.rows })
        break
      case 'answer':
        setAnswer(event.answer)
        setChartType(event.chart_type)
        break
      case 'error':
        setError(event.error)
        break
      default:
        break
    }
  }

  useEffect(() => {
    if (!result || !chartRef.current) return
    const chart = echarts.init(chartRef.current)
    chart.setOption(buildOption(chartType, result.columns, result.rows))
    const onResize = () => chart.resize()
    window.addEventListener('resize', onResize)
    return () => {
      window.removeEventListener('resize', onResize)
      chart.dispose()
    }
  }, [result, chartType])

  return (
    <div style={{ maxWidth: 900, margin: '0 auto', padding: 24 }}>
      <h1>Text-to-SQL 数据分析</h1>
      <div style={{ display: 'flex', gap: 8 }}>
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && ask()}
          placeholder="例如：各品类销售额是多少？"
          style={{ flex: 1, padding: 8 }}
        />
        <button onClick={ask} disabled={loading}>
          {loading ? '查询中…' : '查询'}
        </button>
      </div>

      {error && <div style={{ color: 'red', marginTop: 12 }}>❌ {error}</div>}

      {schema.length > 0 && (
        <div style={{ marginTop: 12 }}>📊 涉及表：{schema.join(', ')}</div>
      )}

      {sql && (
        <pre style={{ background: '#f5f5f5', padding: 12, borderRadius: 4 }}>
          {sql}
        </pre>
      )}

      {result && (
        <table border="1" style={{ borderCollapse: 'collapse', marginTop: 12 }}>
          <thead>
            <tr>
              {result.columns.map((c) => (
                <th key={c} style={{ padding: '4px 12px' }}>{c}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {result.rows.map((row, i) => (
              <tr key={i}>
                {row.map((cell, j) => (
                  <td key={j} style={{ padding: '4px 12px' }}>{String(cell)}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {result && chartType !== 'table' && (
        <div ref={chartRef} style={{ width: '100%', height: 400, marginTop: 12 }} />
      )}

      {answer && (
        <div style={{ marginTop: 12, lineHeight: 1.6 }}>💡 {answer}</div>
      )}
    </div>
  )
}
