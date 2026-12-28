class Layout:
    def __init__(self):
        self._sites = {"LYS": {"city": "Lyon", "zones": ["A", "B"]}, "CDG": {"city": "Paris", "zones": ["A"]}}

    def sites(self):
        return [{"id": key, "city": value["city"]} for key, value in self._sites.items()]

    def site(self, site_id: str):
        return self._sites.get(site_id)

    def zones(self, site_id: str):
        site = self.site(site_id)
        return site["zones"] if site else []


layout = Layout()
