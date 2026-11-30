import scrapy
from urllib.parse import urljoin
from ...items import CategoryItem


class RetalierCategoriesSpider(scrapy.Spider):

    name = "gopink_cat"

    allowed_domains = ["https://gopinkish.com/en/"]

    start_urls = ["https://gopinkish.com/en/"]

    # ------------------------------------------------------
    # SITE DETAILS
    # ------------------------------------------------------

    site_code = "GOPINKDZ"
    category_table = f"{site_code}_Categories"

    custom_settings = {
        "DEFAULT_REQUEST_HEADERS": {
            "Accept": "text/html,application/xhtml+xml",
            "User-Agent": "Mozilla/5.0",
        }
    }

    # ------------------------------------------------------
    # URL HELPER
    # ------------------------------------------------------

    def base_url_join(self, url):

        return urljoin("https://gopinkish.com/en/", url)

    # ------------------------------------------------------
    # DYNAMIC CATEGORY FIELD NAMES
    # ------------------------------------------------------

    def get_category_keys(self, level):

        if level == 2:

            return (
                "sub_category_name",
                "sub_category_url",
                "sub_category_level",
                "sub_subcategories",
            )

        elif level == 3:

            return (
                "sub_sub_category_name",
                "sub_sub_category_url",
                "sub_sub_category_level",
                "sub_sub_subcategories",
            )

        else:

            prefix = "sub_" + "sub_" * (level - 3)

            return (
                f"{prefix}subcategory_name",
                f"{prefix}subcategory_url",
                f"{prefix}subcategory_level",
                f"{prefix}subcategories",
            )

    # ------------------------------------------------------
    # RECURSIVE SUBCATEGORY EXTRACTION USING XPATH
    # ------------------------------------------------------

    def extract_subcategories(self, parent_selector, level=2):

        subcategories = []

        seen = set()

        # Select only direct child categories
        category_items = parent_selector.xpath('./li[contains(@class,"nasa-tax-item")]')

        for child in category_items:

            # Category name
            name = child.xpath('./a[contains(@class,"nasa-filter-item")]/text()').get()

            # Category URL
            url = child.xpath('./a[contains(@class,"nasa-filter-item")]/@href').get()

            if not name or not url:
                continue

            name = name.strip()

            url = self.base_url_join(url.strip())

            if not name or not url:
                continue

            key = (name.lower(), url)

            if key in seen:
                continue

            seen.add(key)

            print(f"{'  ' * level}LEVEL {level}: {name}", flush=True)

            print(f"{'  ' * level}URL: {url}", flush=True)

            # ----------------------------------------------
            # EXTRACT NESTED SUBCATEGORIES
            # ----------------------------------------------

            nested_ul = child.xpath('./ul[contains(@class,"children")]')

            nested_categories = []

            if nested_ul:

                nested_categories = self.extract_subcategories(nested_ul[0], level + 1)

            # ----------------------------------------------
            # DYNAMIC FIELD NAMES
            # ----------------------------------------------

            name_key, url_key, level_key, children_key = self.get_category_keys(level)

            category = {
                name_key: name,
                url_key: url,
                level_key: level,
                children_key: nested_categories,
            }

            subcategories.append(category)

        return subcategories

    # ------------------------------------------------------
    # MAIN PARSE
    # ------------------------------------------------------

    def parse(self, response):

        print("\n############################################")
        print("GOPINKISH CATEGORY SPIDER")
        print("STATUS:", response.status)
        print("URL:", response.url)
        print("############################################\n")

        seen_categories = set()

        # ----------------------------------------------
        # MAIN CATEGORY XPATH
        # ----------------------------------------------

        main_categories = response.xpath(
            '//div[@id="nasa-mobile-cat-filter"]'
            '/ul[contains(@class,"nasa-top-cat-filter")]'
            '/li[contains(@class,"nasa-tax-item")]'
        )

        print("TOTAL TOP-LEVEL CATEGORIES:", len(main_categories), flush=True)

        for main_category in main_categories:

            # Main category name
            main_name = main_category.xpath(
                './a[contains(@class,"nasa-filter-item")]/text()'
            ).get()

            # Main category URL
            main_url = main_category.xpath(
                './a[contains(@class,"nasa-filter-item")]/@href'
            ).get()

            if not main_name or not main_url:
                continue

            main_name = main_name.strip()

            main_url = response.urljoin(main_url.strip())

            key = (main_name.lower(), main_url)

            if key in seen_categories:
                continue

            seen_categories.add(key)

            print("\nMAIN CATEGORY:", main_name, flush=True)

            print("URL:", main_url, flush=True)

            # ------------------------------------------
            # EXTRACT SUBCATEGORIES
            # ------------------------------------------

            nested_ul = main_category.xpath('./ul[contains(@class,"children")]')

            subcategories = []

            if nested_ul:

                subcategories = self.extract_subcategories(nested_ul[0], level=2)

            print("SUBCATEGORY COUNT:", len(subcategories), flush=True)
            # print("SUBCATEGORY COUNT:", subcategories, flush=True)
            # exit()

            # ------------------------------------------
            # YIELD CATEGORY ITEM
            # ------------------------------------------

            yield CategoryItem(
                category_name=main_name,
                category_url=main_url,
                parent_id=1,
                category_table=self.category_table,
                category_level=1,
                subcategories=subcategories,
            )
