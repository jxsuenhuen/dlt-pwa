"""Personal job radar role policy, applied before ingest and notification."""
import re
EXCLUDE=re.compile(r"外贸|经理|主管|总监|负责人|外销|\b(manager|director|supervisor|head|chief|lead|foreign trade|international trade)\b",re.I)
INCLUDE=re.compile(r"订单|助理|专员|SAP|ERP|跟单|\b(order|assistant|specialist|coordinator|administrator|associate|clerk)\b",re.I)
DOMAIN=re.compile(r"订单|跟单|SAP|ERP|商务|销售支持|销售助理|客户服务|采购|运营|交付|供应链|order|customer service|customer care|sales support|sales assistant|inside sales|commercial|purchas|procurement|operations|fulfil|delivery|supply chain|sales administration",re.I)
def eligible(title,description=""):
    return bool(not EXCLUDE.search(title) and INCLUDE.search(title) and DOMAIN.search(title+" "+description))
if __name__=="__main__":
    assert eligible("Order Support")
    assert eligible("SAP Specialist")
    assert eligible("Solutions Assistant","order processing")
    assert not eligible("外贸经理","订单")
    assert not eligible("Order Management Manager")
    assert not eligible("Marketing Assistant","social media")
    print("Role policy checks passed")
