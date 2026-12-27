"""Unpack the archives and leave the PS3 formats untouched."""

from . import Target


class OriginalFiles(Target):
    id = "original"
    title = "Original files"
    summary = "Unpacked PS3 formats, untouched. For research and modding."
    default_folder = "output/original"
    order = 10

    def export(self, job):
        job.extract(job.resources, job.out)
