# The library's crates in build order, each with the ones that it uses.
crates='lz4
dataframe_codecs
zstd
dataframe_calendar
dataframe_decimals
dataframe_floats
dataframe_texts
dataframe_frame dataframe_floats'

names=$(echo "$crates" | cut -d' ' -f1)
all=$(echo $names | tr ' ' ,)

# Print the compiler's argument for each crate, and for the public one.
links() {
    echo "$crates" | while read -r name uses; do
        echo "$name=$PWD/$name/src/lib.rt,core,os,std${uses:+,$uses}"
    done
    echo "dataframe=$PWD/src/lib.rt,core,os,std,$all"
}
