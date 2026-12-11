import scrapy

from ...items import CategoryItem


class AfroSmartShopCategoriesSpider(scrapy.Spider):

    name = "afro_cat"

    allowed_domains = [
        "https://www.afrosmartshop.cm/product-category/beauty-health-personal-care/"
    ]
    start_urls = [
        "https://www.afrosmartshop.cm/product-category/beauty-health-personal-care/"
    ]

    # ------------------------------------------------------
    # SITE DETAILS
    # ------------------------------------------------------

    site_code = "AFROCM"
    category_table = "AFROCM_Categories"

    # ------------------------------------------------------
    # MAIN PARSE
    # ------------------------------------------------------

    def parse(self, response):

        print("\n############################################")
        print("AFRO SMART SHOP CATEGORY SPIDER")
        print("STATUS:", response.status)
        print("URL:", response.url)
        print("############################################\n")

        seen_categories = set()

        # Find category list
        category_list = response.xpath('//ul[contains(@class, "wd-scroll-content")]')

        print(
            "CATEGORY LIST FOUND:",
            len(category_list),
            flush=True,
        )

        if not category_list:

            print(
                "ERROR: wd-scroll-content not found.",
                flush=True,
            )

            return

        # All direct li items are main categories
        main_categories = category_list.xpath('./li[contains(@class, "cat-item")]')

        print(
            "TOTAL MAIN CATEGORIES:",
            len(main_categories),
            flush=True,
        )

        for category_li in main_categories:

            category_link = category_li.xpath('./a[contains(@class, "pf-value")]')

            category_name = category_link.xpath("normalize-space(.)").get()

            category_url = category_link.xpath("./@href").get()

            if not category_name or not category_url:
                continue

            category_name = category_name.strip()
            category_url = response.urljoin(category_url.strip())

            # Remove duplicates using URL, not category name
            key = category_url.rstrip("/").lower()

            if key in seen_categories:
                continue

            seen_categories.add(key)

            print("\nMAIN CATEGORY:", category_name)
            print("URL:", category_url)
            print("LEVEL: 1")

            yield CategoryItem(
                category_name=category_name,
                category_url=category_url,
                parent_id=1,
                category_table=self.category_table,
                category_level=1,
                subcategories=[],
            )

        print(
            "\nTOTAL UNIQUE MAIN CATEGORIES:",
            len(seen_categories),
            flush=True,
        )
