import scrapy
import sys
from urllib.parse import urljoin

from ...items import CategoryItem


class RetailerCategoriesSpider(scrapy.Spider):

    name = "kap_cat"

    allowed_domains = ["https://www.kapruka.com/"]
    start_urls = ["https://www.kapruka.com/"]

    # ------------------------------------------------------
    # SITE DETAILS
    # ------------------------------------------------------

    # site_id = 1
    site_code = "KPRKSL"
    category_table = f"{site_code}_Categories"

    # ------------------------------------------------------
    # PARSE
    # ------------------------------------------------------

    def parse(self, response):

        print()
        print("############################################")
        print("KAPRUKA CATEGORY SPIDER")
        print("############################################")
        print("STATUS:", response.status)
        print("URL:", response.url)
        print()

        # ==================================================
        # CATEGORY EXTRACTION USING XPATH
        # ==================================================

        categories = []

        seen_categories = set()

        # ==================================================
        # FIND ALL MAIN CATEGORIES - LEVEL 1
        # ==================================================

        main_categories = response.xpath(
            '//ul[.//ul[contains(@class, "submenu")]]'
            '/li[./a[1] and ./ul[contains(@class, "submenu")]]'
        )

        # Find the menu items from the same menu container.
        # Include categories without submenus as well.

        menu_container = response.xpath('//ul[.//ul[contains(@class, "submenu")]][1]')

        if menu_container:

            main_categories = menu_container.xpath("./li[./a[1]]")

        print(
            "MAIN CATEGORY COUNT:",
            len(main_categories),
            flush=True,
        )

        for main_li in main_categories:

            # --------------------------------------------------
            # MAIN CATEGORY NAME AND URL
            # --------------------------------------------------

            main_name = main_li.xpath(
                "normalize-space(./a[1]//text()[normalize-space()][last()])"
            ).get()

            # Extract visible text from the main anchor,
            # excluding image alt text.

            # main_name = main_li.xpath(
            #     'normalize-space(string-join(./a[1]/text() | ./a[1]/span//text(), " "))'
            # ).get()
            main_name = main_li.xpath("normalize-space(./a[1])").get()

            if not main_name:
                continue

            main_name = " ".join(main_name.split())

            main_url = main_li.xpath("./a[1]/@href").get()

            if not main_url:
                continue

            main_url = response.urljoin(main_url)

            # Ignore empty and heading-only menu items.

            if main_name.lower() in [
                "kapruka services",
                "about kapruka",
            ]:
                continue

            # --------------------------------------------------
            # FIND SUBCATEGORIES
            # --------------------------------------------------

            sub_categories = main_li.xpath(
                './ul[contains(concat(" ", normalize-space(@class), " "), " submenu ")]/li[./a[1]]'
            )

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

            subcategories = []

            seen_subcategories = set()

            print(
                "SUB CATEGORY COUNT:",
                len(sub_categories),
                flush=True,
            )

            for sub_li in sub_categories:

                # --------------------------------------------------
                # SUBCATEGORY NAME AND URL
                # --------------------------------------------------

                # sub_name = sub_li.xpath(
                #     'normalize-space(string-join(./a[1]/text() | ./a[1]/span//text(), " "))'
                # ).get()
                sub_name = sub_li.xpath("normalize-space(./a[1])").get()

                if not sub_name:
                    continue

                sub_name = " ".join(sub_name.split())

                sub_url = sub_li.xpath("./a[1]/@href").get()

                if not sub_url:
                    continue

                sub_url = response.urljoin(sub_url)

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
                # ADD LEVEL 2 CATEGORY
                # ==================================================

                subcategories.append(
                    {
                        "sub_category_name": sub_name,
                        "sub_category_url": sub_url,
                        "sub_category_level": 2,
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

        print()
        print("############################################")
        print("KAPRUKA CATEGORY EXTRACTION COMPLETED")
        print("TOTAL MAIN CATEGORIES:", len(categories))
        print("############################################")
