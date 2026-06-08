from pipeline.download import ClusterDownloader

downloader = ClusterDownloader()

downloader.download_cluster_images(
    cluster_id=9,
    output_dir="output/cluster_exports",
    # crop_faces=False
)