import {describe,it,expect} from 'vitest';
import {unzipSync,strFromU8} from 'fflate';
import {csv,workbook} from '../adminExport';

describe('Bảng quản trị',()=>{
  const cells=[['Học phần','Nhật ký'],['  =1+2','"A, B"\n<Tạo> & sửa']];
  it('quotes CSV and prevents active spreadsheet cells',()=>{
    expect(csv(cells)).toContain("\"'  =1+2\",\"\"\"A, B\"\"\n<Tạo> & sửa\"");
  });
  it('encodes Vietnamese and potentially active data as Excel inline text',()=>{
    const zip=unzipSync(workbook(cells));
    const xml=strFromU8(zip['xl/worksheets/sheet1.xml']);
    expect(xml).toContain('&lt;Tạo&gt; &amp; sửa');
    expect(xml).toContain('Học phần');
    expect(xml).not.toContain('<f>');
    expect(xml.match(/inlineStr/g)).toHaveLength(4);
    expect(strFromU8(zip['xl/_rels/workbook.xml.rels'])).toContain('worksheets/sheet1.xml');
  });
});
