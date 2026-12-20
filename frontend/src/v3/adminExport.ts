import {zipSync} from 'fflate';

const strToU8=(text:string)=>new Uint8Array(new TextEncoder().encode(text));

type Row = (string|null)[];
export function csv(rows:Row[]) {
  return '\ufeff'+rows.map(row=>row.map(cell=>{
    const text=cell??'';
    const safe=/^(?:\s*[=+\-@＝＋－＠]|[\t\r\n])/.test(text)?"'"+text:text;
    return '"'+safe.replaceAll('"','""')+'"';
  }).join(',')).join('\r\n');
}

// Only text cells. The export contains exactly the visible columns and no workbook links.
export function workbook(rows:Row[]) {
  const ns='http://schemas.openxmlformats.org';
  const rel=ns+'/officeDocument/2006/relationships';
  const relation=(type:string,path:string)=>strToU8('<Relationships xmlns="'+ns+'/package/2006/relationships">'+
    '<Relationship Id="rId1" Type="'+rel+'/'+type+'" Target="'+path+'"/></Relationships>');
  const main=ns+'/spreadsheetml/2006/main';
  const content='application/vnd.openxmlformats-officedocument.spreadsheetml.';
  const sheet=rows.map(row=>'<row>'+row.map(v=>{
    const text=(v??'').replace(/[^\t\n\r\u0020-\ud7ff\ue000-\ufffd\u{10000}-\u{10ffff}]/gu,'')
      .replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
    return '<c t="inlineStr"><is><t xml:space="preserve">'+text+'</t></is></c>';
  }).join('')+'</row>').join('');
  return zipSync({
    '[Content_Types].xml':strToU8('<Types xmlns="'+ns+'/package/2006/content-types">'+
      '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'+
      '<Override PartName="/xl/workbook.xml" ContentType="'+content+'sheet.main+xml"/>'+
      '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="'+content+'worksheet+xml"/></Types>'),
    '_rels/.rels':relation('officeDocument','xl/workbook.xml'),
    'xl/_rels/workbook.xml.rels':relation('worksheet','worksheets/sheet1.xml'),
    'xl/workbook.xml':strToU8('<workbook xmlns="'+main+'" xmlns:r="'+rel+'"><sheets><sheet name="QBankCTU" sheetId="1" r:id="rId1"/></sheets></workbook>'),
    'xl/worksheets/sheet1.xml':strToU8('<worksheet xmlns="'+main+'"><sheetData>'+sheet+'</sheetData></worksheet>'),
  });
}

export function downloadRows(name:string,format:'csv'|'xlsx',rows:Row[]){
  const blob=format==='csv'?new Blob([csv(rows)],{type:'text/csv;charset=utf-8'}):
    new Blob([new Uint8Array(workbook(rows))],{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'});
  const link=document.createElement('a');
  link.href=URL.createObjectURL(blob);
  link.download=name+'.'+format;
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),1000);
}
