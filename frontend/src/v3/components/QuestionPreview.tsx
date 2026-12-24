type Row=Record<string,unknown>;
const rows=(value:unknown):Row[]=>Array.isArray(value)?value.filter(x=>x&&typeof x==='object'):[];
const strings=(value:unknown):string[]=>Array.isArray(value)?value.map(String):[];

export function QuestionPreview({question:q}:{question:Row}){
  const options=rows(q.options);
  const key=new Set([...strings(q.correct_option_ids),String(q.correct_option_id??'')]);
  const right=rows(q.right_items);
  const sequence=rows(q.items);
  const pairs=(q.correct_pairs??{}) as Row;
  const sources=rows(q.resolved_evidences);
  return <section className="qb-response">
    <p className="qb-meta">{String(q.question_type)} · Bloom {String(q.generated_bloom_level)} · {String(q.predicted_difficulty)}
      {q.requested_clo_id ? ' · CLO '+String(q.requested_clo_id):''}</p>
    {!!q.stimulus&&<blockquote>{String(q.stimulus)}</blockquote>}
    <h3>Đáp án và cách chấm</h3>
    {options.map(o=><div className={key.has(String(o.option_id))?'qb-option qb-option--answer':'qb-option'} key={String(o.option_id)}>
      <b>{String(o.option_id)}. {String(o.text)}</b> {key.has(String(o.option_id))&&<strong>✓ Đáp án đúng</strong>}
      {!!o.rationale&&<p>{String(o.rationale)}</p>}</div>)}
    {typeof q.correct_boolean==='boolean'&&<p>{q.correct_boolean?'Đúng':'Sai'} {String(q.false_basis_explanation??'')}</p>}
    {q.question_type==='TYPE-04'&&<p>Chấp nhận {strings(q.accepted_answers).join(' / ')}</p>}
    {rows(q.left_items).map(item=><div className="qb-option" key={String(item.item_id)}>{String(item.text)} → {String(
      right.find(r=>r.item_id===pairs[String(item.item_id)])?.text??'Chưa ghép')}</div>)}
    {!!sequence.length&&<ol>{strings(q.correct_order).map(id=><li key={id}>{String(sequence.find(i=>i.item_id===id)?.text??id)}</li>)}</ol>}
    <p>Trọng số {String(q.score_weight??'—')} {String(q.scoring_policy??'')}</p>
    <h3>Giải thích</h3><p>{String(q.explanation??'')}</p>
    <h3>Đối chiếu tài liệu nguồn</h3>
    {sources.map((s,i)=><details key={i}><summary>{String(s.handle)} · {strings(s.page_numbers).length?'Trang '+strings(s.page_numbers).join(', '):String(s.block_id)}</summary>
      <blockquote>{String(s.exact_source_text)}</blockquote>
      <p>{String(s.document_version_id)} · {strings(s.source_span_ids).join(', ')}</p>
      <code>{String(s.content_hash)}</code></details>)}
    <details><summary>Thông tin kỹ thuật</summary><pre className="qb-detail">{JSON.stringify(q,null,2)}</pre></details>
  </section>;
}