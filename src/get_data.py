import os
import re
import time
import json
import asyncio
import copy
import pandas as pd
import requests
from pathlib import Path
from typing import Dict, List, Optional, Set, Literal, Tuple
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from urllib.parse import urljoin
from pydantic import RootModel, BaseModel
from lxml import etree

# local module
from configs.global_config import PAPER_DOWNLOAD_DIR
from utils.logger import logger
from utils.helpers import retry
from utils.request import SemanticScholarRequester, PDFDownloader

load_dotenv()


class DownloadTask(BaseModel):
    doi: str
    title: str


class Tasks(RootModel[Dict[str, DownloadTask]]):
    ...



@retry(times=3, delay=30, exceptions=(Exception,))
def get_pubmed_details(pmid: str) -> Dict[str, str]:
    """
    Fetch paper details from PubMed using PMID.

    Args:
        pmid (str): PubMed ID

    Returns:
        dict: Dictionary containing title, doi, authors, journal, etc.
    """
    try:
        # Use PubMed eutils API
        url = f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id={pmid}&retmode=xml"

        response = requests.get(url)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, "xml")

        article = soup.find("PubmedArticle")
        if not article:
            return {"title": "", "doi": "", "journal": "", "authors": ""}

        # Extract title
        title_elem = article.find("ArticleTitle")
        title = title_elem.text.strip() if title_elem else ""

        # Extract DOI
        doi = ""
        article_ids = article.find_all("ArticleId")
        for article_id in article_ids:
            if article_id.get("IdType") == "doi":
                doi = article_id.text.strip()
                break

        # Extract PMC
        pmc = ""
        article_ids = article.find_all("ArticleId")
        for article_id in article_ids:
            if article_id.get("IdType") == "pmc":
                pmc = article_id.text.strip()
                break

        # Extract journal
        journal_elem = article.find("Title")
        journal = journal_elem.text.strip() if journal_elem else ""

        # Extract authors (first few)
        authors = []
        author_list = article.find("AuthorList")
        if author_list:
            for author in author_list.find_all("Author")[:3]:  # First 3 authors
                last_name = author.find("LastName")
                first_name = author.find("ForeName")
                if last_name:
                    author_name = last_name.text.strip()
                    if first_name:
                        author_name += f" {first_name.text.strip()}"
                    authors.append(author_name)

        authors_str = ", ".join(authors)
        if len(author_list.find_all("Author")) > 3:
            authors_str += " et al."

        return {"title": title, "doi": doi, "pmc": pmc, "journal": journal, "authors": authors_str}

    except Exception as e:
        print(f"Error fetching PubMed details for PMID {pmid}: {e}")
        return {"title": "", "doi": "", "pmc": "", "journal": "", "authors": ""}


def get_abstract(url):
    try:
        r = requests.get(url)
        html = etree.HTML(r.text)
        ele = html.xpath('//*[@id="eng-abstract"]/p/text()')
        if ele:
            return ele[0].strip()
        else:
            return ''
    except Exception as e:
        return ''


@retry(times=3, delay=30, exceptions=(Exception,))
def get_geo_metadata(gse_id: str) -> Dict[str, str]:
    """
    Fetch metadata for a GEO dataset given its GSE ID.

    Args:
        gse_id (str): GEO Series accession number (e.g. 'GSE122080')

    Returns:
        dict: Dictionary containing:
            - title: Study title
            - summary: Study description/summary
            - overall_design: Study design information
            - citations: List of citations with DOI and PMID information

    Raises:
        ValueError: If GSE ID is invalid or data cannot be retrieved
        ConnectionError: If there are network issues
    """

    # Validate GSE ID format
    if not gse_id.startswith("GSE") or not gse_id[3:].isdigit():
        raise ValueError(
            "Invalid GSE ID format. Must start with 'GSE' followed by numbers"
        )

    # Use GEO's direct API
    url = f"https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc={gse_id}&targ=self&form=xml&view=quick"
    proxies = {
        'socks5': f'https://{os.getenv("PROXY_USER")}:{os.getenv("PROXY_PWD")}@{os.getenv("PROXY_HOST")}:{os.getenv("PROXY_PORT")}'
    }

    try:
        # Fetch the record
        response = requests.get(url, proxies=proxies)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, "xml")

        # Find the Series element
        series = soup.find("Series")
        if not series:
            raise ValueError(f"No metadata found for GSE ID: {gse_id}")

        # Extract metadata with error handling
        try:
            title = series.find("Title").text.strip()
        except (AttributeError, TypeError):
            title = ""

        try:
            summary = series.find("Summary").text.strip()
        except (AttributeError, TypeError):
            summary = ""

        try:
            design = series.find("Overall-Design").text.strip()
        except (AttributeError, TypeError):
            design = ""

            # Extract citations from Pubmed-ID elements
        citations = []
        try:
            pubmed_elements = series.find_all("Pubmed-ID")

            for pubmed_element in pubmed_elements:
                if pubmed_element:
                    pmid = pubmed_element.text.strip()

                    # For now, just store the PMID
                    # In a more complete implementation, you could fetch paper details from PubMed API
                    pubmed_url = f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
                    abstract = get_abstract(pubmed_url)
                    citations.append(
                        {
                            "pmid": pmid,
                            "pubmed_url": pubmed_url,
                            "doi": "",  # Would need to fetch from PubMed API
                            "title": "",  # Would need to fetch from PubMed API
                            "full_citation": f"PMID: {pmid}",
                            "abstract": abstract,
                        }
                    )
        except (AttributeError, TypeError):
            citations = []

        # Validate that we got at least some data
        if not any([title, summary, design]):
            raise ValueError(f"No metadata content found for GSE ID: {gse_id}")

        return {
            "title": title,
            "summary": summary,
            "overall_design": design,
            "citations": citations,
        }

    except requests.exceptions.RequestException as e:
        raise ConnectionError(f"Failed to fetch data from GEO: {str(e)}")
    except Exception as e:
        raise ValueError(f"Failed to parse GEO response: {str(e)}")


def move_task(
    task_manager: Dict[str, Tasks], 
    doi: str, 
    from_task: Literal['pending', 'success', 'failed'], 
    to_task: Literal['pending', 'success', 'failed']
) -> None:
    """
    Move a task from one task to another.
    """
    task_manager[to_task].root[doi] = task_manager[from_task].root[doi]
    task_manager[from_task].root.pop(doi)
    with open(PAPER_DOWNLOAD_DIR.parent.joinpath(f'{to_task}.json'), 'w') as f:
        data = task_manager[to_task].model_dump()
        json.dump(data, f, indent=4, ensure_ascii=False)
    with open(PAPER_DOWNLOAD_DIR.parent.joinpath(f'{from_task}.json'), 'w') as f:
        data = task_manager[from_task].model_dump()
        json.dump(data, f, indent=4, ensure_ascii=False)

@retry(times=3, delay=30, exceptions=(Exception,))
def get_paper_with_doi(doi: str, output_dir: Path, file_name: str, task_manager: Dict[str, Tasks]) -> None:
    """
    Get a paper with a DOI and save it to a directory. From Sci-Hub.
    Aborted because of the DDoS ban.
    """
    headers = {
        'authority': 'sci-hub.red',
        'method': 'GET',
        'path': f'/{doi}',
        'scheme': 'https',
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36',
        "Accept": "application/pdf,application/x-pdf,*/*",
        "Accept-Language": "en-US,en;q=0.9",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "Upgrade-Insecure-Requests": "1"
    }
    proxies = {
        'socks5': f'https://{os.getenv("PROXY_USER")}:{os.getenv("PROXY_PWD")}@{os.getenv("PROXY_HOST")}:{os.getenv("PROXY_PORT")}'
    }
    base_url = 'https://sci-hub.red'
    url = f'{base_url}/{doi}'
    response = requests.get(url, headers=headers, proxies=proxies)
    response.raise_for_status()
    pattern = r'(?<=src=").+?\.pdf'
    pdf_url = re.findall(pattern, response.text)
    if pdf_url:
        pdf_url = urljoin(base_url, pdf_url[0])
        pdf_response = requests.get(pdf_url, headers=headers, proxies=proxies)
        pdf_response.raise_for_status()
        if pdf_response.headers.get('Content-Type') != 'application/pdf':
            logger.error(f"Sci-Hub: Not a PDF file: {doi}")
            raise Exception(f"Sci-Hub: Not a PDF file: {doi}")
        file_name = file_name or doi.replace('/', '-')
        with open(output_dir.joinpath(f"{file_name}.pdf"), "wb") as f:
            f.write(pdf_response.content)
        # Update the task manager, remove the doi from the pending tasks and add it to the success tasks
        move_task(task_manager, doi, 'pending', 'success')
        logger.info(f"Sci-Hub: Downloaded paper: {doi} to {output_dir.joinpath(f'{file_name}.pdf')}")
    else:
        logger.error(f"Sci-Hub: No PDF URL found for DOI: {doi}")
        # Update the task manager, remove the doi from the pending tasks and add it to the failed tasks
        move_task(task_manager, doi, 'pending', 'failed')


def test_doi_exist(gse_id: str) -> bool:
    """
    Test if a DOI exists for a given GSE ID.
    """
    metadata = get_geo_metadata(gse_id)
    citations = metadata.get("citations", [])
    if not citations:
        logger.info(f"No citations found for GSE ID: {gse_id}")
        return False
    
    for citation in citations:
        pmid = citation.get("pmid", "")
        paper_details = get_pubmed_details(pmid)
        if paper_details.get("doi", ""):
            logger.info(f"DOI: {paper_details['doi']} found for GSE ID: {gse_id}, PMID: {pmid}, URL: {citation.get('pubmed_url', '')}")
            return True
        else:
            logger.info(f"No DOI found for GSE ID: {gse_id}, PMID: {pmid}")
    return False


def download_all_papers(
    gse_ids: List[str],
    reinit_failed: bool = False,
    headless: bool = True,
    use_sci_hub: bool = True,
    use_semantic_scholar: bool = True
) -> Dict[str, Tasks]:
    """
    Download all papers for a given GSE ID.
    """

    def get_doi_title(gse_id: str) -> Tuple[Optional[str], Optional[str]]:
        """
        Get the DOI and title for a given GSE ID.
        """
        logger.debug(f"Getting metadata for GSE ID: {gse_id}")
        try:
            metadata = get_geo_metadata(gse_id)
        except Exception as e:
            logger.error(f"Failed to get metadata for GSE ID: {gse_id}, error: {e}")
            return None, None
        citations = metadata.get("citations", [])
        for citation in citations:
            pmid = citation.get("pmid", "")
            if pmid:
                logger.debug(f"Getting paper details for PMID: {pmid}")
                paper_details = get_pubmed_details(pmid)
                doi = paper_details.get("doi", "")
                if doi:
                    return doi, paper_details["title"].strip('.')
        return None, None

    def build_tasks(gse_ids: List[str]):
        """
        Use pydantic to manage the tasks, the tasks are stored in the json files.
        The tasks are:
        - pending: The tasks that are pending to be downloaded.
        - success: The tasks that are successfully downloaded.
        - failed: The tasks that are failed to be downloaded.
        """
        task_manager = {'no_doi': Tasks(dict())}
        for task in ['pending', 'success', 'failed']:
            task_path = PAPER_DOWNLOAD_DIR.parent.joinpath(f'{task}.json')
            if task_path.exists():
                with open(task_path, 'r') as f:
                    data = f.read()
                    tasks = json.loads(data)
                    task_manager[task] = Tasks(tasks)
            else:
                task_manager[task] = Tasks(dict())
                # Build the pending tasks as there is no pending.json file
                if task == 'pending':
                    for gse_id in gse_ids:
                        doi, title = get_doi_title(gse_id)
                        if doi:
                            task_manager['pending'].root[doi] = DownloadTask(doi=doi, title=title)
                        else:
                            logger.warning(f"No DOI found for GSE ID: {gse_id}")
                            task_manager['no_doi'].root[gse_id] = DownloadTask(doi='', title='')
                            with open(PAPER_DOWNLOAD_DIR.parent.joinpath('no_doi.json'), 'w') as f:
                                data = task_manager['no_doi'].model_dump()
                                json.dump(data, f, indent=4, ensure_ascii=False)
                    # Save the tasks to the json files
                    with open(str(task_path), 'w') as f:
                        data = task_manager[task].model_dump()
                        json.dump(data, f, indent=4, ensure_ascii=False)
        return task_manager


    requester = SemanticScholarRequester(asyncio.Queue())
    pdf_downloader = PDFDownloader(str(PAPER_DOWNLOAD_DIR), headless=headless)

    task_manager = build_tasks(gse_ids)

    if reinit_failed:
        task_manager['pending'].root.update(task_manager['failed'].root)
        task_manager['failed'] = Tasks(dict())

    if use_sci_hub:
        to_be_downloaded = list(task_manager['pending'].root.keys())
        for doi in to_be_downloaded:
            try:
                get_paper_with_doi(doi, PAPER_DOWNLOAD_DIR, task_manager['pending'].root[doi].title, task_manager)
            except Exception as e:
                logger.error(f"Failed to download paper: {doi}, error: {e}")
                move_task(task_manager, doi, 'pending', 'failed')

    if use_semantic_scholar:
        to_be_downloaded = list(task_manager['failed'].root.keys())
        for doi in to_be_downloaded:
            logger.info(f"Downloading paper: {doi}")
            pdf_url = requester.get_pdf_url_by_doi(doi)
            if pdf_url: 
                filepath = pdf_downloader.download_pdf(
                    pdf_url, 
                    str(PAPER_DOWNLOAD_DIR.joinpath(f'{task_manager['failed'].root[doi].title}.pdf'))
                )
                if filepath:
                    # Update the task manager, remove the doi from the failed tasks and add it to the success tasks
                    logger.info(f"Downloaded paper: {task_manager['failed'].root[doi].title} to {filepath}")
                    move_task(task_manager, doi, 'failed', 'success')
                else:
                    logger.error(f"Semantic Scholar: Failed to download paper: {doi}")
            else:
                logger.error(f"Semantic Scholar: No PDF URL found for DOI: {doi}")

    return task_manager


# Example usage:
if __name__ == "__main__":
    # # Get GSE metadata
    # try:
    #     gse_id = "GSE122088"
    #     metadata = get_geo_metadata(gse_id)
    #     print("GSE ID:", gse_id)
    #     print("URL:", f"https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc={gse_id}")
    #     print("Title:", metadata["title"])
    #     print("\nSummary:", metadata["summary"])
    #     print("\nStudy Design:", metadata["overall_design"])

    #     print("\nCitations:")
    #     if metadata["citations"]:
    #         for i, citation in enumerate(metadata["citations"], 1):
    #             print(f"\n  Paper {i}:")
    #             print(f"    PMID: {citation['pmid']}")
    #             print(f"    PubMed URL: {citation['pubmed_url']}")
    #             if citation["doi"]:
    #                 print(f"    DOI: {citation['doi']}")
    #             if citation["title"]:
    #                 print(f"    Title: {citation['title']}")
    #     else:
    #         print("  No citations available")
    # except Exception as e:
    #     print(f"Error: {str(e)}")


    # Use PMID to get paper details
    # try:
    #     pmid = "32907621"
    #     paper_details = get_pubmed_details(pmid)
    #     print("PMID:", pmid)
    #     print("Title:", paper_details["title"])
    #     print("DOI:", paper_details["doi"])
    #     print("PMC:", paper_details["pmc"])
    #     print("Journal:", paper_details["journal"])
    #     print("Authors:", paper_details["authors"])
    # except Exception as e:
    #     print(f"Error: {str(e)}")


    # Download paper with DOI
    # try:
    #     doi = "10.1084/jem.20171440"
    #     get_paper_with_doi(doi)
    # except Exception as e:
    #     print(f"Error: {str(e)}")


    # # Test DOI exist
    # df = pd.read_csv('/home/kido/avinasi/clockbase/src/data/sample.csv')
    # for gse_id in df['gse_id']:
    #     test_doi_exist(gse_id)


    # Download all papers
    df = pd.read_csv('/home/kido/avinasi/clockbase/src/data/significant/significant_df_Genetic.csv')
    print(f'Total GSE IDs: {len(df)}')
    gse_ids = df['gse_id'].tolist()
    failed_doi = download_all_papers(gse_ids, reinit_failed=False, use_sci_hub=True, use_semantic_scholar=True)
    print(failed_doi)


    # pending = Tasks({
    #     '10.1084/jem.20171440': DownloadTask(doi='10.1084/jem.20171440', title='Rapid activation of tumor-associated macrophages boosts preexisting tumor immunity'),
    #     '10.1016/j.cell.2015.06.025': DownloadTask(doi='10.1016/j.cell.2015.06.025', title='Genetic Variation Determines PPARγ Function and Anti-diabetic Drug Response In Vivo'),
    #     '10.1016/j.celrep.2021.109971': DownloadTask(doi='10.1016/j.celrep.2021.109971', title='Integrated genomic and proteomic analyses identify stimulus-dependent molecular changes associated with distinct modes of skeletal muscle atrophy'),
    #     '10.1016/j.celrep.2020.108252': DownloadTask(doi='10.1016/j.celrep.2020.108252', title='Identification of Fibroblast Activation Protein as an Osteogenic Suppressor and Anti-osteoporosis Drug Target'),
    #     '10.1016/j.celrep.2021.110171': DownloadTask(doi='10.1016/j.celrep.2021.110171', title='Macrophages are metabolically heterogeneous within the tumor microenvironment'),
    #     '10.1016/j.celrep.2019.11.061': DownloadTask(doi='10.1016/j.celrep.2019.11.061', title='Discrimination of Dormant and Active Hematopoietic Stem Cells by G0 Marker Reveals Dormancy Regulation by Cytoplasmic Calcium'),
    #     '10.1016/j.mce.2022.111722': DownloadTask(doi='10.1016/j.mce.2022.111722', title='Long non-coding RNA G23Rik attenuates fasting-induced lipid accumulation in mouse liver'),
    # })
    # d = pending.model_dump_json(indent=4)
    # ...
