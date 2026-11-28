import scrapy
import sys
from urllib.parse import urljoin

from ...items import CategoryItem


class RetailerCategoriesSpider(scrapy.Spider):

    name = "realcosme_cat"

    allowed_domains = ["https://www.realcosmetics.jo/"]
    start_urls = ["https://www.realcosmetics.jo/"]

    # ------------------------------------------------------
    # SITE DETAILS
    # ------------------------------------------------------

    # site_id = 1
    site_code = "COSMEJO"
    category_table = "COSMEJO_Categories"

    # ------------------------------------------------------
    # PARSE
    # ------------------------------------------------------

    def parse(self, response):

        print()
        print("############################################")
        print("REAL COSMETICS CATEGORY SPIDER")
        print("############################################")
        print("STATUS:", response.status)
        print("URL:", response.url)
        print()

        # ==================================================
        # CATEGORY EXTRACTION
        # ==================================================

        categories = []

        seen_categories = set()

        # ==================================================
        # MAIN CATEGORIES - LEVEL 1
        # ==================================================

        main_categories = response.xpath(
            '//div[contains(@class, "main-menu")]'
            '/nav/ul[contains(@class, "fdul001")]/li'
        )

        print(
            "MAIN CATEGORY COUNT:",
            len(main_categories),
            flush=True,
        )

        for main_li in main_categories:

            # --------------------------------------------------
            # MAIN CATEGORY NAME AND URL
            # --------------------------------------------------

            main_name = main_li.xpath("normalize-space(./a[1])").get()

            main_url = main_li.xpath("./a[1]/@href").get()

            if not main_name:
                continue

            main_name = main_name.strip()

            # --------------------------------------------------
            # SKIP BRANDS
            # --------------------------------------------------

            if main_name.upper() == "BRANDS":
                print(
                    "SKIPPING BRANDS MENU",
                    flush=True,
                )
                continue

            if not main_url:
                continue

            main_url = response.urljoin(main_url)

            # --------------------------------------------------
            # DUPLICATE CHECK - LEVEL 1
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
            print("CATEGORY LEVEL: 1")

            # ==================================================
            # SUBCATEGORIES - LEVEL 2
            # ==================================================

            subcategories = []

            seen_subcategories = set()

            # Each mega-menu column contains a UL.
            # The mega-menu-title LI represents Level 2.

            sub_category_columns = main_li.xpath(
                './ul[contains(@class, "mega-menu")]/li/ul'
            )

            print(
                "SUB CATEGORY COLUMNS:",
                len(sub_category_columns),
                flush=True,
            )

            for sub_ul in sub_category_columns:

                # --------------------------------------------------
                # LEVEL 2 CATEGORY HEADING
                # --------------------------------------------------

                sub_li = sub_ul.xpath(
                    './li[contains(concat(" ", normalize-space(@class), " "), " mega-menu-title ")]'
                )

                if not sub_li:
                    continue

                sub_li = sub_li[0]

                sub_name = sub_li.xpath("normalize-space(./a[1])").get()

                sub_url = sub_li.xpath("./a[1]/@href").get()

                if not sub_name or not sub_url:
                    continue

                sub_name = sub_name.strip()

                sub_url = response.urljoin(sub_url)

                # --------------------------------------------------
                # DUPLICATE CHECK - LEVEL 2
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
                print("CATEGORY LEVEL: 2")

                # ==================================================
                # SUB-SUBCATEGORIES - LEVEL 3
                # ==================================================

                sub_subcategories = []

                seen_sub_subcategories = set()

                # Get all LI elements except mega-menu-title.
                # These represent Level 3 categories.

                sub_sub_links = sub_ul.xpath(
                    './li[not(contains(concat(" ", normalize-space(@class), " "), " mega-menu-title "))]'
                )

                print(
                    "SUB-SUB CATEGORY COUNT:",
                    len(sub_sub_links),
                    flush=True,
                )

                for sub_sub_li in sub_sub_links:

                    # --------------------------------------------------
                    # LEVEL 3 NAME AND URL
                    # --------------------------------------------------

                    sub_sub_name = sub_sub_li.xpath("normalize-space(./a[1])").get()

                    sub_sub_url = sub_sub_li.xpath("./a[1]/@href").get()

                    if not sub_sub_name or not sub_sub_url:
                        continue

                    sub_sub_name = sub_sub_name.strip()

                    sub_sub_url = response.urljoin(sub_sub_url)

                    # --------------------------------------------------
                    # DUPLICATE CHECK - LEVEL 3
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
            # ADD MAIN CATEGORY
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
            print("============================================")
            print(
                "SENDING CATEGORY TO PIPELINE:",
                main_name,
                flush=True,
            )

            print(
                "SUBCATEGORY COUNT:",
                len(subcategories),
                flush=True,
            )

            print(
                "CATEGORY DATA:",
                categories[-1],
                flush=True,
            )

            yield CategoryItem(
                category_name=main_name,
                category_url=main_url,
                parent_id=1,
                category_table=self.category_table,
                category_level=1,
                subcategories=subcategories,
            )
