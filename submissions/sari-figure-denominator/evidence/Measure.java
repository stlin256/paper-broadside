package org.apache.joshua.metrics;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

// Storage only. The scoring methods and source reading come from the unmodified SARI.java.
class EvaluationMetric {
    static int numSentences, refsPerSen;
    static String[][] refSentences;
    int suffStatsCount;
    String metricName;
    boolean toBeMinimized;
}

public class Measure extends EvaluationMetric {
    // StatIndex, SARI.java:677-679: ten slots per length. ADD is slots 6,7,8.
    // Keep score() unchanged and vary only the input to its ADD recall division.
    static void emit(SARI scorer, String name, int row, int[] stats) {
        if (stats.length != 41) throw new IllegalArgumentException();
        int[] restricted = stats.clone();
        StringBuilder counts = new StringBuilder();
        for (int n = 0; n < 4; n++) {
            int off = 10*n;
            restricted[off+8] = stats[off+6];
            for (int t = 6; t <= 8; t++) counts.append(" ").append(stats[off+t]);
        }
        System.out.println(name+" "+row+" "+scorer.score(stats)+" "+
                           scorer.score(restricted)+counts);
    }

    static List<String> read(Path p) throws Exception {
        var lines = Files.readAllLines(p);
        if (lines.size() != 359) throw new IllegalArgumentException(p.toString());
        return lines;
    }

    public static void main(String[] args) throws Exception {
        Path dir = Path.of(args[0]), corpus = dir.resolve("turkcorpus");
        String pre = "test.8turkers.tok.";
        Path src = corpus.resolve(pre + "norm");
        refsPerSen = 8;
        numSentences = 359;
        refSentences = new String[numSentences][refsPerSen];
        for (int r = 0; r < refsPerSen; r++) {
            var lines = read(corpus.resolve(pre + "turk." + r));
            for (int i = 0; i < numSentences; i++) refSentences[i][r] = lines.get(i);
        }
        var metric = new SARI(new String[]{"4",src.toString()});
        for (String rel : java.util.Arrays.copyOfRange(args,1,args.length)) {
            var lines = read(dir.resolve(rel));
            for (int i = 0; i < numSentences; i++) {
                int[] stat = metric.suffStats(lines.get(i), i);
                emit(metric,rel,i+1,stat);
            }
        }
    }
}
