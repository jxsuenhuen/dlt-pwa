import json,unittest
from browser_ohr import BASE,candidates,merge

class BrowserTest(unittest.TestCase):
    def test_filter(self):
        base=BASE+"/recruit/job/detail/"
        rows=[[base+"1?from=list","制造业订单助理"],[base+"2","外贸经理"],[base+"3","订单主管"],
              [base+"4","电话销售订单专员"],["https://example.org/recruit/job/detail/5","订单处理"],
              [base+"6","Customer Service Specialist"],[base+"7","供应链助理"],[base+"a/b","订单处理"]]
        self.assertEqual(set(candidates(rows)),{"1","6","7"})
    def test_merge(self):
        source={"12":"订单专员"}
        for raw in ("",None,"[1]","bad json",'{"../":"订单跟单"}'):
            self.assertEqual(merge(source,raw),source)
        self.assertEqual(merge(source,json.dumps({"12":"订单助理","13":"跟单"})),{**source,"13":"跟单"})
