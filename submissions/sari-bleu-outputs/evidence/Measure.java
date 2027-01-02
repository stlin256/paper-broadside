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
                System.out.println(rel+" "+(i+1)+" "+metric.score(stat));
            }
        }
    }
}
