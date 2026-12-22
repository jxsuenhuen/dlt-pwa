"""Niche-employer policy; distinguish industry from occupational function."""
import re
MANAGEMENT=re.compile(r"外贸|经理|主管|总监|负责人|外销|\b(manager|director|supervisor|head|chief|lead|foreign trade|international trade)\b",re.I)
OCCUPATION=re.compile(r"财务|会计|成本|预算|审计|税务|研发|工程|技术|工艺|设备|质检|市场营销|人事|招聘|软件开发|\b(cost|controller|controlling|finance|financial|accountant|accounting|audit|tax|technology|technical|engineering|engineer|quality|marketing|recruiter|software|developer)\b",re.I)
PURE_SALES=re.compile(r"电话销售|电商客服|业务开发|销售代表|销售专员|销售业务员|销售员|销售顾问|销售工程师|客户开发|生产操作|\b(business development|telesales|sales representative|sales executive|sales specialist|sales consultant|account executive|salesperson)\b",re.I)
DIRECT=re.compile(r"订单|跟单|\border\b",re.I)
ERP=re.compile(r"SAP|ERP",re.I)
SUPPORT=re.compile(r"助理|专员|协调员|\b(assistant|specialist|coordinator|administrator|associate|clerk|representative|officer)\b",re.I)
DOMAIN=re.compile(r"商务|销售支持|销售助理|客户服务|采购|运营|供应链|物流|commercial|customer service|customer care|sales support|sales assistant|inside sales|purchasing|procurement|operations|sales administration|supply[\s-]+chain|logistics",re.I)
EVIDENCE=re.compile(r"订单录入|订单处理|订单管理|订单跟踪|采购订单|销售订单|订单履约|订单执行|订单跟进|订单确认|库存管理|物流协调|交付跟进|供应链协调|order\s+(entry|processing|management|tracking|fulfil[l]?ment|handling|confirmation|administration|coordination)|purchase orders?|sales orders?|customer orders?|process(?:ing)? orders?|inventory management|shipment coordination|delivery coordination|SAP|ERP",re.I)
CHAIN=re.compile(r"供应链|supply[\s-]+chain",re.I)
LARGE=re.compile(r"博世|bosch|阿法拉伐|alfa laval|datwyler|德特威勒|西门子|siemens|丹佛斯|danfoss|赛默飞|thermo fisher|艾默生|emerson|伊顿|eaton|捷普|jabil|应用材料|applied materials|德莎|tesa",re.I)
def eligible(title,description=""):
    if MANAGEMENT.search(title) or OCCUPATION.search(title) or PURE_SALES.search(title):return False
    if DIRECT.search(title):return True
    if SUPPORT.search(title) and (ERP.search(title) or CHAIN.search(title)):return True
    return bool(SUPPORT.search(title) and EVIDENCE.search(description) and (DOMAIN.search(title) or re.search(r"\bassistant\b|助理",title,re.I)))
def niche_employer(company,tags):
    return not LARGE.search(company) and any(x in tags for x in ("小众外企","外企代表处","外企办事处","本地机构")) and "大型外企" not in tags
if __name__=="__main__":
    for title,desc in [("制造业订单助理",""),("Manufacturing Order Coordinator",""),("生产跟单专员",""),("Supply Chain Assistant",""),("Supply Chain Specialist",""),("供应链助理",""),("SAP Specialist",""),("ERP专员",""),("Operations & Administration Specialist","order management"),("Customer Service Officer","SAP order entry and delivery follow-up"),("Solutions Assistant","prepare purchase orders"),("物流协调专员","物流协调"),("Sales Support Specialist","SAP order processing"),("销售助理","订单管理")]:
        assert eligible(title,desc),title
    for title,desc in [("Cost Controller/成本控制专员_XC","ERP delivery"),("Technology Coordinator (eAxle)_ EM","delivery targets"),("制造工程师","订单"),("工程技术助理","SAP订单处理"),("技术支持专员","订单交付协调"),("Production Specialist","production planning"),("外贸经理","订单"),("Marketing Assistant","SAP"),("Solutions Specialist","supplier development"),("Sales Specialist","SAP order processing"),("销售专员","订单管理"),("销售业务员","订单管理"),("销售员","SAP订单处理"),("Business Development Assistant","SAP")]:
        assert not eligible(title,desc),title
    assert not niche_employer("博世（Bosch）",["小众外企"])
    assert not niche_employer("Unknown",["外企"])
    assert niche_employer("Speedgoat",["小众外企"])
    assert niche_employer("苏州本地服务机构",["本地机构"])
    print("Role policy checks passed: manufacturing business roles included")
