import scrapy
import sys
import re
import json
from urllib.parse import urljoin

from ...items import CategoryItem


class RetailerCategoriesSpider(scrapy.Spider):

    name = "makeup_cat"

    allowed_domains = ["makeup.com.ua"]
    start_urls = ["https://makeup.com.ua/ua/"]

    # ------------------------------------------------------
    # SITE DETAILS
    # ------------------------------------------------------

    # site_id = 1
    site_code = "MAKEUPUA"
    category_table = f"{site_code}_Categories"

    domain = "https://makeup.com.ua/ua/"

    # ------------------------------------------------------
    # GET MENU DATA FROM HTML
    # ------------------------------------------------------

    def get_menu(self, html):

        m = re.search(
            r'__staticQueryClientHydrationData\s*=\s*JSON\.parse\(("(?:[^"\\]|\\.)*")\)',
            html,
        )

        if not m:
            return []

        data = json.loads(json.loads(m.group(1)))

        for q in data.get("queries", []):

            if q.get("queryKey", [])[:3] == [
                "shop",
                "common",
                "menu",
            ]:

                return q.get("state", {}).get("data", [])

        return []

    # ------------------------------------------------------
    # CATEGORY VALIDATION
    # ------------------------------------------------------

    @staticmethod
    def is_category(node):

        return (
            node.get("type") == "category"
            and (node.get("title") or "").strip()
            and node.get("link")
        )

    # ------------------------------------------------------
    # PARSE
    # ------------------------------------------------------

    def parse(self, response):

        print()
        print("############################################")
        print("MAKEUPUA CATEGORY SPIDER")
        print("############################################")
        print("STATUS:", response.status)
        print("URL:", response.url)
        print()

        # ==================================================
        # CATEGORY EXTRACTION FROM JSON MENU
        # ==================================================

        categories = []

        seen_categories = set()

        menu = self.get_menu(response.text)

        print("TOTAL MENU ITEMS:", len(menu), flush=True)

        # ==================================================
        # MAIN CATEGORIES - LEVEL 1
        # ==================================================

        main_categories = menu

        print(
            "MAIN CATEGORY COUNT:",
            len(main_categories),
            flush=True,
        )

        for main_node in main_categories:

            if not self.is_category(main_node):
                continue

            # --------------------------------------------------
            # MAIN CATEGORY NAME AND URL
            # --------------------------------------------------

            main_name = (main_node.get("title") or "").strip()

            main_url = main_node.get("link")

            if not main_name:
                continue

            if not main_url:
                continue

            main_url = urljoin(self.domain, main_url)

            # --------------------------------------------------
            # DUPLICATE CHECK - MAIN CATEGORY
            # --------------------------------------------------

            main_key = (
                main_name.lower(),
                main_url,
            )

            if main_key in seen_categories:
                continue

            seen_categories.add(main_key)

            print()
            print("============================================")
            print("MAIN CATEGORY")
            print("NAME:", main_name)
            print("URL:", main_url)
            print("PARENT ID: 1")

            # ==================================================
            # SUBCATEGORIES - LEVEL 2
            # ==================================================

            sub_categories = main_node.get("items", [])

            subcategories = []

            seen_subcategories = set()

            print(
                "SUB CATEGORY COUNT:",
                len(sub_categories),
                flush=True,
            )

            for sub_node in sub_categories:

                if not self.is_category(sub_node):
                    continue

                # --------------------------------------------------
                # SUBCATEGORY NAME AND URL
                # --------------------------------------------------

                sub_name = (sub_node.get("title") or "").strip()

                sub_url = sub_node.get("link")

                if not sub_name:
                    continue

                if not sub_url:
                    continue

                sub_url = urljoin(self.domain, sub_url)

                # --------------------------------------------------
                # DUPLICATE CHECK - SUBCATEGORY
                # --------------------------------------------------

                sub_key = (
                    sub_name.lower(),
                    sub_url,
                )

                if sub_key in seen_subcategories:
                    continue

                seen_subcategories.add(sub_key)

                print()
                print("--------------------------------------------")
                print("SUB CATEGORY:", sub_name)
                print("URL:", sub_url)

                # ==================================================
                # SUB-SUBCATEGORIES - LEVEL 3
                # ==================================================

                sub_sub_categories = sub_node.get("items", [])

                sub_subcategories = []

                seen_sub_subcategories = set()

                print(
                    "SUB-SUB CATEGORY COUNT:",
                    len(sub_sub_categories),
                    flush=True,
                )

                for sub_sub_node in sub_sub_categories:

                    if not self.is_category(sub_sub_node):
                        continue

                    # --------------------------------------------------
                    # SUB-SUBCATEGORY NAME AND URL
                    # --------------------------------------------------

                    sub_sub_name = (sub_sub_node.get("title") or "").strip()

                    sub_sub_url = sub_sub_node.get("link")

                    if not sub_sub_name:
                        continue

                    if not sub_sub_url:
                        continue

                    sub_sub_url = urljoin(
                        self.domain,
                        sub_sub_url,
                    )

                    # --------------------------------------------------
                    # DUPLICATE CHECK - SUB-SUBCATEGORY
                    # --------------------------------------------------

                    sub_sub_key = (
                        sub_sub_name.lower(),
                        sub_sub_url,
                    )

                    if sub_sub_key in seen_sub_subcategories:
                        continue

                    seen_sub_subcategories.add(sub_sub_key)

                    print(
                        "    SUB-SUB CATEGORY:",
                        sub_sub_name,
                        flush=True,
                    )

                    print(
                        "    URL:",
                        sub_sub_url,
                        flush=True,
                    )

                    # --------------------------------------------------
                    # ADD LEVEL 3 CATEGORY
                    # --------------------------------------------------

                    sub_subcategories.append(
                        {
                            "sub_sub_category_name": sub_sub_name,
                            "sub_sub_category_url": sub_sub_url,
                            "sub_sub_category_level": 3,
                        }
                    )

                # ==================================================
                # ADD LEVEL 2 CATEGORY
                # ==================================================

                subcategories.append(
                    {
                        "sub_category_name": sub_name,
                        "sub_category_url": sub_url,
                        "sub_category_level": 2,
                        "sub_subcategories": sub_subcategories,
                    }
                )

            # ==================================================
            # ADD MAIN CATEGORY TO LOCAL LIST
            # ==================================================

            categories.append(
                {
                    "category_name": main_name,
                    "category_url": main_url,
                    "category_level": 1,
                    "subcategories": subcategories,
                }
            )

            # ==================================================
            # SEND MAIN CATEGORY TO PIPELINE
            # ==================================================

            print()
            print("SENDING CATEGORY TO PIPELINE:", main_name, flush=True)

            print(
                "SUBCATEGORY COUNT:",
                len(subcategories),
                flush=True,
            )

            # print(categories)
            # exit()

            yield CategoryItem(
                category_name=main_name,
                category_url=main_url,
                parent_id=1,
                category_table=self.category_table,
                category_level=1,
                subcategories=subcategories,
            )
